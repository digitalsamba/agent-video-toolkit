CREATE TABLE samples (
  id INTEGER PRIMARY KEY,
  pin TEXT NOT NULL,
  tick INTEGER NOT NULL,
  recorded INTEGER NOT NULL DEFAULT (unixepoch()),
  sample TEXT
);
