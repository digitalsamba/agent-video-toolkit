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
