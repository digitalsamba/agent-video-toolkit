-- Install only on a fresh fixture database after schema.sql.
CREATE TABLE handoff (
  slot INTEGER PRIMARY KEY CHECK(slot=1) REFERENCES lease(slot),
  label TEXT NOT NULL, armed INTEGER NOT NULL, deadline INTEGER NOT NULL,
  receipt INTEGER NOT NULL CHECK(receipt BETWEEN 1 AND 9007199254740991),
  committed INTEGER NOT NULL
) STRICT;
CREATE TRIGGER require_pending BEFORE INSERT ON handoff
WHEN EXISTS(SELECT 1 FROM handoff) OR NOT EXISTS(
  SELECT 1 FROM lease WHERE slot=NEW.slot AND mode='fixture' AND receipt IS NULL
    AND label=NEW.label AND armed=NEW.armed AND deadline=NEW.deadline
    AND NEW.committed=unixepoch() AND NEW.committed BETWEEN armed AND deadline-60
)
BEGIN
  SELECT RAISE(ABORT,'Mismatched or expired fixture handoff');
END;
CREATE TRIGGER keep_handoff BEFORE DELETE ON handoff
BEGIN
  SELECT RAISE(ABORT,'Retain fixture handoff');
END;
CREATE TRIGGER immutable_handoff BEFORE UPDATE ON handoff
BEGIN
  SELECT RAISE(ABORT,'Immutable fixture handoff');
END;
CREATE TRIGGER simulate_dispatch AFTER INSERT ON handoff
BEGIN
  INSERT INTO fixture VALUES(NEW.receipt,NEW.label);
END;
CREATE TABLE recovered (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  recovered_at INTEGER NOT NULL
) STRICT;
CREATE TRIGGER verify_recovery BEFORE UPDATE OF receipt ON lease
WHEN OLD.receipt IS NULL AND NEW.receipt IS NOT NULL
BEGIN
  SELECT CASE WHEN NOT EXISTS (
    SELECT 1 FROM handoff WHERE slot=NEW.slot AND label=NEW.label AND armed=NEW.armed
    AND deadline=NEW.deadline AND receipt=NEW.receipt AND NEW.mode='fixture'
  ) THEN RAISE(ABORT,'Missing matching handoff') END;
  INSERT INTO recovered VALUES(NEW.slot,unixepoch());
END;
