"""One corpus mutation at a time, shared by the CLI and admin worker."""

from contextlib import contextmanager, closing
from pathlib import Path
import sqlite3


@contextmanager
def corpus_job_lock(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / 'corpus_job_lock.db', timeout=0)) as db:
        try:
            db.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError:
            raise RuntimeError('Another crawl or publication is running') from None
        try:
            yield
        finally:
            db.rollback()
