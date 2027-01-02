-- A separate synthetic provider database. It cannot access the controller ledger.
CREATE TABLE fixture (id INTEGER PRIMARY KEY, label TEXT NOT NULL) STRICT;
CREATE TABLE provider_event (
  seq INTEGER PRIMARY KEY, account INTEGER NOT NULL, launch_key INTEGER NOT NULL,
  user_agent TEXT NOT NULL, created INTEGER NOT NULL, contract INTEGER UNIQUE NOT NULL
) STRICT;
CREATE TABLE request (
  seq INTEGER PRIMARY KEY, label TEXT NOT NULL, user_agent TEXT NOT NULL, created INTEGER NOT NULL DEFAULT (unixepoch())
) STRICT;
CREATE TRIGGER issue_contract AFTER INSERT ON request
BEGIN
  INSERT INTO fixture VALUES(1+abs(random()%1000000000),NEW.label);
  INSERT INTO provider_event(account,launch_key,user_agent,created,contract)
  VALUES(7,11,NEW.user_agent,NEW.created,last_insert_rowid());
END;
