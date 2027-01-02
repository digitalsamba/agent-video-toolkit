-- A scheduled claim and receipt attachment commit together.
CREATE TABLE scheduled_claim (
  slot INTEGER PRIMARY KEY CHECK(slot=1) REFERENCES handoff(slot),
  scheduled INTEGER NOT NULL CHECK(scheduled>0)
) STRICT;
CREATE TRIGGER claim_once BEFORE INSERT ON scheduled_claim
WHEN EXISTS(SELECT 1 FROM scheduled_claim) OR NOT EXISTS(
  SELECT 1 FROM lease l JOIN handoff h USING(slot)
  WHERE l.mode='fixture' AND l.receipt IS NULL AND l.label=h.label
    AND l.armed=h.armed AND l.deadline=h.deadline AND NEW.scheduled>=h.committed
)
BEGIN
  SELECT RAISE(ABORT,'Invalid scheduled claim');
END;
CREATE TRIGGER apply_claim AFTER INSERT ON scheduled_claim
BEGIN
  UPDATE lease SET receipt=(SELECT receipt FROM handoff WHERE slot=NEW.slot),revision=revision+1
  WHERE slot=NEW.slot AND receipt IS NULL;
END;
CREATE TRIGGER require_claim BEFORE UPDATE OF receipt ON lease
WHEN OLD.receipt IS NULL AND NEW.receipt IS NOT NULL
  AND NOT EXISTS(SELECT 1 FROM scheduled_claim WHERE slot=NEW.slot)
BEGIN
  SELECT RAISE(ABORT,'Missing scheduled claim');
END;
CREATE TRIGGER retain_claim BEFORE DELETE ON scheduled_claim
BEGIN
  SELECT RAISE(ABORT,'Retain scheduled claim');
END;
CREATE TRIGGER freeze_claim BEFORE UPDATE ON scheduled_claim
BEGIN
  SELECT RAISE(ABORT,'Immutable scheduled claim');
END;
CREATE TRIGGER freeze_first_check_insert BEFORE INSERT ON first_check
WHEN EXISTS(SELECT 1 FROM first_check)
BEGIN
  SELECT RAISE(ABORT,'Retain fixture evidence');
END;
CREATE TRIGGER freeze_first_check_update BEFORE UPDATE ON first_check
BEGIN
  SELECT RAISE(ABORT,'Retain fixture evidence');
END;
CREATE TRIGGER freeze_first_check_delete BEFORE DELETE ON first_check
BEGIN
  SELECT RAISE(ABORT,'Retain fixture evidence');
END;
CREATE TRIGGER freeze_recovered_insert BEFORE INSERT ON recovered
WHEN EXISTS(SELECT 1 FROM recovered)
BEGIN
  SELECT RAISE(ABORT,'Retain fixture evidence');
END;
CREATE TRIGGER freeze_recovered_update BEFORE UPDATE ON recovered
BEGIN
  SELECT RAISE(ABORT,'Retain fixture evidence');
END;
CREATE TRIGGER freeze_recovered_delete BEFORE DELETE ON recovered
BEGIN
  SELECT RAISE(ABORT,'Retain fixture evidence');
END;
