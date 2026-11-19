CREATE TABLE IF NOT EXISTS users (
  email      TEXT UNIQUE,
  google_id  TEXT UNIQUE,
  is_enabled BOOLEAN NOT NULL CHECK (is_enabled IN (0, 1)),
  is_admin   BOOLEAN NOT NULL CHECK (is_admin IN (0, 1)),
  CHECK (email IS NOT NULL OR google_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS auth_sessions (
  token_hash  TEXT UNIQUE,
  issued_at   DATETIME NOT NULL, -- ISO 8601 timestamp
  expires_at  DATETIME NOT NULL, -- ISO 8601 timestamp
  user_id     TEXT NOT NULL,
  user_email  TEXT NOT NULL,
  user_name   TEXT NOT NULL,
  host_domain TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS machines (
  id              TEXT PRIMARY KEY NOT NULL,
  remote_id       TEXT NOT NULL UNIQUE,
  token_hash      TEXT NOT NULL,
  status          TEXT NOT NULL,
  physical_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reservations (
  id             TEXT PRIMARY KEY NOT NULL,
  machine_id     TEXT NOT NULL REFERENCES machines (id),
  user_google_id TEXT NOT NULL REFERENCES users (google_id),
  status         TEXT NOT NULL,
  type           TEXT NOT NULL,
  starts_at      DATETIME NOT NULL,  -- ISO 8601 timestamp
  ends_at        DATETIME NOT NULL,  -- ISO 8601 timestamp
  password_sent  BOOLEAN NOT NULL CHECK (password_sent IN (0, 1))
);
