-- Install after schema.sql on a fresh controller database only.
CREATE TABLE dispatch (
  slot INTEGER PRIMARY KEY CHECK(slot=1) REFERENCES lease(slot),
  scheduled INTEGER NOT NULL, sent INTEGER NOT NULL, tag TEXT NOT NULL UNIQUE
) STRICT;
CREATE TRIGGER single_dispatch BEFORE INSERT ON dispatch
WHEN EXISTS(SELECT 1 FROM dispatch) OR NOT EXISTS(
  SELECT 1 FROM lease WHERE slot=1 AND mode='fixture' AND receipt IS NULL
    AND deadline=armed+300 AND NEW.scheduled>=armed AND NEW.sent>=NEW.scheduled
    AND NEW.sent=unixepoch() AND NEW.sent<armed+75 AND NEW.sent-NEW.scheduled<=15
)
BEGIN
  SELECT RAISE(ABORT,'Dispatch unavailable');
END;
CREATE TRIGGER freeze_dispatch BEFORE UPDATE ON dispatch
BEGIN
  SELECT RAISE(ABORT,'Immutable dispatch');
END;
CREATE TRIGGER retain_dispatch BEFORE DELETE ON dispatch
BEGIN
  SELECT RAISE(ABORT,'Consumed dispatch');
END;
CREATE TABLE incident (
  slot INTEGER PRIMARY KEY CHECK(slot=1), detected INTEGER NOT NULL
) STRICT;
CREATE TABLE observation (
  ordinal INTEGER PRIMARY KEY CHECK(ordinal IN (1,2)),
  scheduled INTEGER NOT NULL, seen INTEGER NOT NULL,
  event INTEGER NOT NULL, created INTEGER NOT NULL, contract INTEGER NOT NULL
) STRICT;
CREATE TRIGGER validate_observation BEFORE INSERT ON observation
WHEN EXISTS(SELECT 1 FROM incident) OR NEW.ordinal!=(SELECT count(*)+1 FROM observation)
  OR NOT EXISTS(
    SELECT 1 FROM lease l JOIN dispatch d USING(slot)
    WHERE l.slot=1 AND l.mode='fixture' AND l.receipt IS NULL
      AND NEW.created>=d.sent AND NEW.created<l.armed+75
      AND NEW.scheduled>=l.armed+135 AND NEW.seen>=NEW.scheduled
      AND NEW.contract BETWEEN 1 AND 9007199254740991 AND NEW.event>0
  ) OR (NEW.ordinal=2 AND NOT EXISTS(
    SELECT 1 FROM observation WHERE ordinal=1 AND event=NEW.event AND created=NEW.created
      AND contract=NEW.contract AND NEW.scheduled>=scheduled+60 AND NEW.seen>=seen+45
  ))
BEGIN
  SELECT RAISE(ABORT,'Inconsistent audit evidence');
END;
CREATE TRIGGER attach_fixture AFTER INSERT ON observation WHEN NEW.ordinal=2
BEGIN
  UPDATE lease SET receipt=NEW.contract,revision=revision+1 WHERE slot=1 AND receipt IS NULL;
END;
CREATE TRIGGER require_observations BEFORE UPDATE OF receipt ON lease
WHEN NEW.receipt IS NOT NULL AND NOT EXISTS(
  SELECT 1 FROM observation WHERE ordinal=2 AND contract=NEW.receipt
)
BEGIN
  SELECT RAISE(ABORT,'Two observations required');
END;
CREATE TRIGGER freeze_observation BEFORE UPDATE ON observation
BEGIN
  SELECT RAISE(ABORT,'Immutable observation');
END;
CREATE TRIGGER retain_observation BEFORE DELETE ON observation
BEGIN
  SELECT RAISE(ABORT,'Retain observations');
END;
