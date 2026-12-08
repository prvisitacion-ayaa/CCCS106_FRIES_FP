"""SQLite connection setup and schema creation."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name       TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash   TEXT NOT NULL,
    salt            TEXT NOT NULL,
    course          TEXT NOT NULL DEFAULT '',
    year_level      TEXT NOT NULL DEFAULT '',
    role            TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    profile_picture TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS notes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title            TEXT NOT NULL,
    subject          TEXT NOT NULL,
    topic            TEXT NOT NULL DEFAULT '',
    course           TEXT NOT NULL DEFAULT '',
    level            TEXT NOT NULL DEFAULT '',
    description      TEXT NOT NULL DEFAULT '',
    content          TEXT NOT NULL DEFAULT '',
    file_name        TEXT NOT NULL DEFAULT '',
    file_path        TEXT NOT NULL DEFAULT '',
    keywords         TEXT NOT NULL DEFAULT '',
    status           TEXT NOT NULL DEFAULT 'Draft'
        CHECK (status IN ('Draft', 'Pending', 'Approved', 'Rejected', 'Archived')),
    accuracy_score   REAL,
    points_awarded   INTEGER NOT NULL DEFAULT 0,
    reviewer_comment TEXT NOT NULL DEFAULT '',
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT NOT NULL DEFAULT (datetime('now')),
    deleted_at       TEXT
);

CREATE TABLE IF NOT EXISTS saved_notes (
    user_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    note_id  INTEGER NOT NULL REFERENCES notes (id) ON DELETE CASCADE,
    saved_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, note_id)
);

CREATE TABLE IF NOT EXISTS points_ledger (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    note_id    INTEGER REFERENCES notes (id) ON DELETE SET NULL,
    delta      INTEGER NOT NULL,
    reason     TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS redemptions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    feature_key TEXT NOT NULL,
    cost        INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, feature_key)
);

CREATE TABLE IF NOT EXISTS reference_materials (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    subject    TEXT NOT NULL,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS activity_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id   INTEGER REFERENCES users (id) ON DELETE SET NULL,
    action     TEXT NOT NULL,
    detail     TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS password_resets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    code_hash  TEXT NOT NULL,
    salt       TEXT NOT NULL,
    created_ts REAL NOT NULL,
    expires_ts REAL NOT NULL,
    attempts   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS settings (
    user_id INTEGER NOT NULL,
    key     TEXT NOT NULL,
    value   TEXT NOT NULL,
    PRIMARY KEY (user_id, key)
);

CREATE INDEX IF NOT EXISTS idx_notes_owner ON notes (owner_id);
CREATE INDEX IF NOT EXISTS idx_notes_status ON notes (status);
CREATE INDEX IF NOT EXISTS idx_ledger_user ON points_ledger (user_id);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection with foreign keys enforced (SQLite leaves them off by default)."""
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn



def initialize(conn: sqlite3.Connection) -> None:
    """Create all tables on first run and apply database migrations safely."""
    with conn:
        conn.executescript(SCHEMA)

        # Get existing columns in the notes table.
        notes_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(notes)")
        }

        # Add file_path to older databases.
        if "file_path" not in notes_columns:
            conn.execute(
                "ALTER TABLE notes ADD COLUMN file_path TEXT NOT NULL DEFAULT ''"
            )

        # Add keywords to older databases.
        if "keywords" not in notes_columns:
            conn.execute(
                "ALTER TABLE notes ADD COLUMN keywords TEXT NOT NULL DEFAULT ''"
            )

        # Get existing columns in the users table.
        user_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(users)")
        }

        # Add profile_picture to older databases.
        if "profile_picture" not in user_columns:
            conn.execute(
                "ALTER TABLE users ADD COLUMN profile_picture TEXT NOT NULL DEFAULT ''"
            )

