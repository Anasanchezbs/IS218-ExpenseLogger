"""SQLite connection, schema and small upgrades. Uses only the Python standard library."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    expires_at INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    category     TEXT NOT NULL,
    spent_on     TEXT NOT NULL,
    note         TEXT NOT NULL DEFAULT '',
    request_id   TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_expenses_user ON expenses(user_id);
"""

# Columns added after the first working slice. A database saved by the older
# version gets them added on startup, so nobody loses their saved expenses.
UPGRADES = [
    ("users", "display_name", "TEXT NOT NULL DEFAULT ''"),
    ("sessions", "expires_at", "INTEGER"),
    ("expenses", "request_id", "TEXT"),
]

# One save per form: the same user can't save the same form (request_id) twice.
AFTER_UPGRADES = """
CREATE UNIQUE INDEX IF NOT EXISTS idx_expenses_request
    ON expenses(user_id, request_id) WHERE request_id IS NOT NULL;
"""


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        for table, column, definition in UPGRADES:
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.executescript(AFTER_UPGRADES)
        conn.commit()
    finally:
        conn.close()
