CREATE TABLE event (
  seq INTEGER PRIMARY KEY,
  at_ms INTEGER NOT NULL,
  actor TEXT,
  kind TEXT NOT NULL,
  cause TEXT,
  data TEXT NOT NULL CHECK(json_valid(data)),
  previous TEXT NOT NULL,
  hash TEXT NOT NULL UNIQUE
) STRICT;
CREATE TRIGGER immutable_update BEFORE UPDATE ON event BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER immutable_delete BEFORE DELETE ON event BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TABLE control (
  id INTEGER PRIMARY KEY,
  action TEXT NOT NULL,
  agent TEXT
) STRICT;
PRAGMA user_version=1;
