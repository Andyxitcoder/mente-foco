CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  public_id TEXT NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('estudante', 'ouvinte')),
  state TEXT NOT NULL CHECK (state IN ('matching', 'waiting', 'paired')),
  room_id TEXT,
  paired_with TEXT,
  created_at INTEGER NOT NULL,
  queue_expires_at INTEGER NOT NULL,
  last_seen_at INTEGER NOT NULL,
  last_send_at INTEGER NOT NULL DEFAULT 0,
  last_send_marker TEXT
);

CREATE INDEX IF NOT EXISTS users_queue
  ON users(role, state, created_at);
CREATE INDEX IF NOT EXISTS users_room
  ON users(room_id);

CREATE TABLE IF NOT EXISTS rooms (
  id TEXT PRIMARY KEY,
  key_iv TEXT NOT NULL,
  key_ciphertext TEXT NOT NULL,
  created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
  room_id TEXT NOT NULL,
  seq INTEGER NOT NULL,
  sender_id TEXT NOT NULL,
  iv TEXT NOT NULL,
  ciphertext TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  PRIMARY KEY (room_id, seq)
);

CREATE TABLE IF NOT EXISTS badges (
  token_hash TEXT PRIMARY KEY,
  expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS closed_tokens (
  token_hash TEXT PRIMARY KEY,
  expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS ratings (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  total INTEGER NOT NULL DEFAULT 0,
  count INTEGER NOT NULL DEFAULT 0
);

INSERT OR IGNORE INTO ratings(id, total, count) VALUES (1, 0, 0);
