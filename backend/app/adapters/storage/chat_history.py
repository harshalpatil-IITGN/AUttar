"""Add history tables without changing existing crawl or publication data."""

from pathlib import Path
import sqlite3
from datetime import datetime, timezone

from backend.app.domain.live_snapshot import DATABASE

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY NOT NULL,
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY NOT NULL,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS interactions (
        id TEXT PRIMARY KEY NOT NULL,
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        request_id TEXT NOT NULL UNIQUE,
        masked_question TEXT NOT NULL,
        verified_answer_json TEXT NOT NULL,
        sources_json TEXT NOT NULL,
        followups_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    )""",
    'CREATE INDEX IF NOT EXISTS sessions_user_updated ON sessions(user_id, updated_at)',
    'CREATE INDEX IF NOT EXISTS interactions_session_created ON interactions(session_id, created_at)',
    'CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires_at)',
)


def migrate_history(database: Path):
    with sqlite3.connect(database) as connection:
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('BEGIN IMMEDIATE')
        for statement in SCHEMA:
            connection.execute(statement)
        if connection.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Database foreign key validation failed')


if __name__ == '__main__':
    # Preserve a recoverable copy before altering the real corpus database.
    backup = DATABASE.with_name('auttar.before-history-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '.db')
    with sqlite3.connect(DATABASE) as source, sqlite3.connect(backup) as target:
        source.backup(target)
    migrate_history(DATABASE)
    print('History tables created and foreign keys validated. Existing data retained.')
