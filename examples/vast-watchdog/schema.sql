-- One non-reusable slot per V1 drill. Times are UTC Unix seconds.
CREATE TABLE lease (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  mode TEXT NOT NULL CHECK(mode IN ('fixture','observe','destroy')),
  label TEXT UNIQUE NOT NULL,
  armed INTEGER NOT NULL,
  deadline INTEGER NOT NULL CHECK(deadline BETWEEN armed+60 AND armed+900),
  receipt INTEGER CHECK(receipt>0),
  state TEXT NOT NULL DEFAULT 'pending',
  checked INTEGER, attempted INTEGER, acknowledged INTEGER, absent INTEGER,
  revision INTEGER NOT NULL DEFAULT 0
) STRICT;
CREATE TRIGGER immutable BEFORE UPDATE ON lease
WHEN NEW.label IS NOT OLD.label OR NEW.armed IS NOT OLD.armed
  OR NEW.deadline IS NOT OLD.deadline OR NEW.mode IS NOT OLD.mode
  OR (OLD.receipt IS NOT NULL AND NEW.receipt IS NOT OLD.receipt)
BEGIN
  SELECT RAISE(ABORT,'Immutable V1 intent');
END;
CREATE TABLE fixture (id INTEGER PRIMARY KEY, label TEXT NOT NULL) STRICT;
CREATE TRIGGER keep_slot BEFORE DELETE ON lease
BEGIN
  SELECT RAISE(ABORT,'Retain V1 slot');
END;
CREATE TRIGGER single_slot BEFORE INSERT ON lease WHEN EXISTS(SELECT 1 FROM lease)
BEGIN
  SELECT RAISE(ABORT,'Consumed V1 slot');
END;
CREATE TABLE pulse (
  scheduled INTEGER PRIMARY KEY,
  seen INTEGER NOT NULL
) STRICT;
CREATE VIEW readiness AS
WITH latest AS (SELECT scheduled, seen FROM pulse ORDER BY scheduled DESC LIMIT 1)
SELECT b.seen AS last_seen, b.seen-a.seen AS gap,
       CASE WHEN b.seen-a.seen BETWEEN 45 AND 75
             AND unixepoch()-b.seen BETWEEN 0 AND 30
             AND a.seen-a.scheduled BETWEEN 0 AND 15
             AND b.seen-b.scheduled BETWEEN 0 AND 15
             AND NOT EXISTS(SELECT 1 FROM lease)
            THEN 1 ELSE 0 END AS ready
FROM latest b LEFT JOIN pulse a ON a.scheduled=b.scheduled-60;
CREATE TRIGGER require_ready BEFORE INSERT ON lease
WHEN NEW.mode='fixture' AND NOT EXISTS(SELECT 1 FROM lease)
  AND NOT EXISTS(SELECT 1 FROM readiness WHERE ready=1)
BEGIN
  SELECT RAISE(ABORT,'Wait for two fresh scheduled checks');
END;
CREATE TABLE first_check (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  checked INTEGER NOT NULL,
  state TEXT NOT NULL
) STRICT;
CREATE TRIGGER record_first_check AFTER UPDATE OF checked ON lease
WHEN OLD.checked IS NULL AND NEW.checked IS NOT NULL
BEGIN
  INSERT INTO first_check VALUES(NEW.slot, NEW.checked, NEW.state);
END;
CREATE TRIGGER seed_fixture AFTER INSERT ON lease
WHEN NEW.mode='fixture' AND NEW.receipt IS NOT NULL
BEGIN
  SELECT CASE WHEN NOT EXISTS (
    SELECT 1 FROM pulse WHERE seen BETWEEN unixepoch()-30 AND unixepoch()
    AND scheduled=(SELECT max(scheduled) FROM pulse)
  ) THEN RAISE(ABORT,'Stale fixture check') END;
  INSERT INTO fixture VALUES(NEW.receipt,NEW.label);
END;
CREATE TABLE alert_delivery (
  scheduled INTEGER PRIMARY KEY,
  accepted INTEGER NOT NULL,
  healthy INTEGER NOT NULL CHECK(healthy IN (0,1))
) STRICT;
