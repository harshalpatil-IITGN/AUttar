"""Local crawl state and atomic page updates in SQLite."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

from backend.app.index_contract import chunk_prefix

SCHEMA = """
CREATE TABLE IF NOT EXISTS crawl_runs (
    id INTEGER PRIMARY KEY, source TEXT NOT NULL, started_at TEXT NOT NULL,
    finished_at TEXT, status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS crawl_items (
    id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES crawl_runs(id),
    url TEXT NOT NULL, canonical_url TEXT, status TEXT NOT NULL, detail TEXT,
    is_pdf INTEGER NOT NULL, redirected INTEGER NOT NULL, chunk_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS crawl_pages (
    url TEXT PRIMARY KEY, content_hash TEXT NOT NULL, text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS crawl_resources (
    url TEXT PRIMARY KEY, canonical_url TEXT NOT NULL,
    etag TEXT, last_modified TEXT
);
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY, url TEXT NOT NULL, tier INTEGER NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS crawl_tombstones (
    url TEXT PRIMARY KEY, retired_at TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS crawl_page_links (
    url TEXT PRIMARY KEY, links TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshot_publications (
    snapshot_id TEXT NOT NULL, index_host TEXT NOT NULL,
    indexed_at TEXT NOT NULL, s3_uri TEXT NOT NULL, record_count INTEGER NOT NULL,
    PRIMARY KEY (snapshot_id, index_host)
);
CREATE TABLE IF NOT EXISTS pinecone_documents (
    index_host TEXT NOT NULL, chunk_id TEXT NOT NULL, record_hash TEXT NOT NULL,
    PRIMARY KEY (index_host, chunk_id)
);
CREATE TABLE IF NOT EXISTS corpus_publication_pending (
    id INTEGER PRIMARY KEY CHECK(id=1), snapshot_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS corpus_active_snapshot (
    id INTEGER PRIMARY KEY CHECK(id=1), snapshot_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_crawl_items_run ON crawl_items(run_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def shingles(text: str) -> tuple[set[tuple[str, ...]], tuple[str, ...]]:
    words = re.findall(r"[\w\u0900-\u097f]+", text.casefold())
    numbers = tuple(re.findall(r"\d+(?:[,.]\d+)*", text))
    return set(zip(words, words[1:], words[2:], words[3:], words[4:])), numbers


class CrawlStore:
    def __init__(self, path: Path):
        self.path = path

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        return self

    def __exit__(self, *_):
        self.db.close()

    def start(self, source: str) -> int:
        with self.db:
            return self.db.execute(
                "INSERT INTO crawl_runs(source, started_at, status) VALUES (?, ?, 'running')",
                (source, now()),
            ).lastrowid

    def finish(self, run_id: int, status: str):
        with self.db:
            self.db.execute("UPDATE crawl_runs SET status=?, finished_at=? WHERE id=?",
                            (status, now(), run_id))

    def record(self, run_id, url, status, *, canonical=None, detail=None, pdf=False,
               redirected=False, chunk_count=0):
        with self.db:
            self.db.execute(
                """INSERT INTO crawl_items(run_id,url,canonical_url,status,detail,is_pdf,redirected,chunk_count)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (run_id, url, canonical, status, detail, pdf, redirected, chunk_count),
            )

    def validators(self, url: str) -> dict:
        row = self.db.execute(
            "SELECT etag, last_modified FROM crawl_resources WHERE url=?", (url,)
        ).fetchone()
        if row is None:
            return {}
        return {key: value for key, value in zip(("If-None-Match", "If-Modified-Since"), row) if value}

    def resource(self, url: str):
        return self.db.execute("SELECT * FROM crawl_resources WHERE url=?", (url,)).fetchone()

    def chunks(self):
        return [json.loads(row[0]) for row in self.db.execute("SELECT payload FROM chunks ORDER BY id")]

    def page_links(self, url):
        row = self.db.execute("SELECT links FROM crawl_page_links WHERE url=?", (url,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_page_links(self, url, links):
        with self.db:
            self.db.execute(
                "INSERT INTO crawl_page_links VALUES (?, ?) ON CONFLICT(url) DO UPDATE SET links=excluded.links",
                (url, json.dumps(links)),
            )

    def _retire(self, canonical: str, reason: str):
        prefix = chunk_prefix(canonical)
        self.db.execute("DELETE FROM chunks WHERE substr(id, 1, ?) = ?", (len(prefix), prefix))
        self.db.execute("DELETE FROM crawl_pages WHERE url=?", (canonical,))
        self.db.execute("DELETE FROM crawl_resources WHERE canonical_url=?", (canonical,))
        self.db.execute("DELETE FROM crawl_page_links WHERE url=?", (canonical,))
        self.db.execute("INSERT OR REPLACE INTO crawl_tombstones VALUES (?,?,?)",
                        (canonical, now(), reason))

    def disappear(self, url: str, reason: str = "disappeared") -> bool:
        # Retirement requires evidence at the canonical address, not merely a broken alias.
        with self.db:
            if self.db.execute("SELECT 1 FROM crawl_pages WHERE url=?", (url,)).fetchone():
                self._retire(url, reason)
                return True
            self.db.execute("DELETE FROM crawl_resources WHERE url=?", (url,))
        return False

    def _duplicate(self, url: str, digest: str, text: str):
        exact = self.db.execute(
            "SELECT url FROM crawl_pages WHERE url<>? AND content_hash=? ORDER BY url LIMIT 1",
            (url, digest),
        ).fetchone()
        if exact:
            return exact["url"]
        outline, numbers = shingles(text)
        if len(outline) < 12:
            return None
        for row in self.db.execute("SELECT url, text FROM crawl_pages WHERE url<>? ORDER BY url", (url,)):
            other, other_numbers = shingles(row["text"])
            if numbers == other_numbers and len(outline & other) / len(outline | other) >= 0.92:
                return row["url"]
        return None

    def save(self, canonical: str, resource: str, headers: dict, text: str, chunks: list[dict],
             *, redirected_from: str | None = None):
        digest = chunks[0]["content_hash"]
        with self.db:
            if redirected_from and redirected_from != canonical and self.db.execute(
                "SELECT 1 FROM crawl_pages WHERE url=?", (redirected_from,)
            ).fetchone():
                self._retire(redirected_from, "redirected")
            row = self.db.execute("SELECT content_hash FROM crawl_pages WHERE url=?", (canonical,)).fetchone()
            stored_url, inserted = canonical, 0
            if row and row["content_hash"] == digest:
                status = "unchanged"
            elif duplicate := self._duplicate(canonical, digest, text):
                if row:
                    self._retire(canonical, "duplicate")
                status, stored_url = "duplicate", duplicate
            else:
                # Preserve request aliases on a normal replacement.
                prefix = chunk_prefix(canonical)
                self.db.execute("DELETE FROM chunks WHERE substr(id, 1, ?) = ?", (len(prefix), prefix))
                self.db.execute(
                    "INSERT OR REPLACE INTO crawl_pages(url,content_hash,text) VALUES (?,?,?)",
                    (canonical, digest, text),
                )
                self.db.executemany(
                    "INSERT INTO chunks(id,url,tier,payload) VALUES (?,?,?,?)",
                    [(chunk["id"], canonical, chunk["tier"], json.dumps(chunk, ensure_ascii=False))
                     for chunk in chunks],
                )
                self.db.execute("DELETE FROM crawl_tombstones WHERE url=?", (canonical,))
                status, inserted = "ok", len(chunks)
            self.db.execute(
                "INSERT OR REPLACE INTO crawl_resources(url,canonical_url,etag,last_modified) VALUES (?,?,?,?)",
                (resource, stored_url, headers.get("etag"), headers.get("last-modified")),
            )
        return status, stored_url, inserted

    def report(self, run_id=None):
        if run_id is None:
            run = self.db.execute("SELECT * FROM crawl_runs ORDER BY id DESC LIMIT 1").fetchone()
        else:
            run = self.db.execute("SELECT * FROM crawl_runs WHERE id=?", (run_id,)).fetchone()
        if run is None:
            return None
        items = self.db.execute(
            "SELECT * FROM crawl_items WHERE run_id=? ORDER BY id", (run["id"],)
        ).fetchall()
        tiers = self.db.execute("SELECT tier, COUNT(*) FROM chunks GROUP BY tier ORDER BY tier")
        statuses = Counter(item["status"] for item in items)
        return {
            "run_id": run["id"], "source": run["source"], "run_status": run["status"],
            "total": len(items), "statuses": dict(sorted(statuses.items())),
            "failures": [{"url": item["url"], "status": item["status"], "detail": item["detail"]}
                         for item in items if item["status"] in {"failed", "blocked_by_robots", "blocked_by_site"}],
            "duplicates": statuses["duplicate"],
            "redirects": sum(item["redirected"] for item in items),
            "short_text_pages": [item["url"] for item in items if item["status"] == "short_text"],
            "pdfs": sum(item["is_pdf"] for item in items),
            "chunks_written": sum(item["chunk_count"] for item in items),
            "current_chunks_per_tier": dict(tiers),
        }
