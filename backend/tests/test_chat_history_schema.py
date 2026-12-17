import sqlite3
import pytest
from backend.app.adapters.storage.chat_history import migrate_history


def test_migration_is_repeatable_and_history_cascades(tmp_path):
    database = tmp_path / 'test.db'
    migrate_history(database)
    migrate_history(database)
    with sqlite3.connect(database) as db:
        db.execute('PRAGMA foreign_keys=ON')
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO sessions VALUES ('bad','missing','title','now','now','later')")
        db.execute("INSERT INTO users VALUES ('u','now')")
        db.execute("INSERT INTO sessions VALUES ('s','u','title','now','now','later')")
        db.execute("INSERT INTO interactions VALUES ('i','s','r','masked','{}','[]','[]','now','later')")
        db.execute("DELETE FROM users WHERE id='u'")
        assert db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0] == 0
        assert db.execute('SELECT COUNT(*) FROM interactions').fetchone()[0] == 0
