CREATE TABLE trial (
  slot INTEGER PRIMARY KEY CHECK (slot = 1),
  contract INTEGER NOT NULL DEFAULT (1000000 + (random() & 2147483647)),
  created INTEGER NOT NULL,
  visible INTEGER NOT NULL CHECK (visible >= created),
  pin TEXT NOT NULL
);
