-- Retain partial sightings across retries, even before a complete match.
CREATE TABLE sighting (
  seq INTEGER PRIMARY KEY,
  contract INTEGER NOT NULL,
  event INTEGER,
  created INTEGER
) STRICT;
CREATE TRIGGER detect_conflict AFTER INSERT ON sighting
WHEN EXISTS(SELECT 1 FROM sighting WHERE contract!=NEW.contract
  OR event!=NEW.event OR created!=NEW.created)
BEGIN
  INSERT OR IGNORE INTO incident VALUES(1,unixepoch());
END;
CREATE TRIGGER latch_conflict AFTER INSERT ON incident
BEGIN
  UPDATE lease SET state='unresolved',revision=revision+1 WHERE slot=1;
END;
CREATE TRIGGER block_conflict BEFORE UPDATE ON lease
WHEN NEW.state!='unresolved' AND EXISTS(SELECT 1 FROM incident)
BEGIN
  SELECT RAISE(ABORT,'Conflicting evidence');
END;
