"""Build and reopen a versioned local snapshot of one approved AU product page."""

import argparse
from hashlib import blake2b, sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from backend.app.domain.retrieval import HybridIndex, Passage, tokens
from backend.app.index_contract import chunk_prefix, index_name

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
DATABASE = DATA / "auttar.db"
SNAPSHOT = DATA / "gate3" / "snapshot.json"
CANONICAL_HOST = "www.au.bank.in"


class WordHashEmbedder:
    """Deterministic local baseline using signed word counts."""

    @property
    def fingerprint(self):
        return {
            "provider": "local", "model": "word-hash", "revision": "1",
            "dimension": 512, "preprocessing": "normalized-word-counts-v1",
        }

    def embed(self, masked_text):
        vector = [0.0] * self.fingerprint["dimension"]
        for word in tokens(masked_text):
            index, sign = divmod(int.from_bytes(blake2b(word.encode(), digest_size=8).digest(), "big"), 2)
            vector[index % len(vector)] += 1.0 if sign else -1.0
        return vector


def in_data(path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(DATA) or resolved == DATA:
        raise ValueError("Gate 3 artifacts must stay inside data/")
    return resolved


def validate_source(url: str, approved_host: str):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != approved_host
            or not parts.path.startswith("/") or parts.query or parts.fragment):
        raise ValueError("Expected a canonical HTTPS source URL on the approved host")


def snapshot_id(source, fingerprint, chunks):
    payload = json.dumps([source, fingerprint, chunks], sort_keys=True, separators=(",", ":"))
    return "gate3-" + sha256(payload.encode("utf-8")).hexdigest()


def build_snapshot(database: Path, url: str, *, approved_host=CANONICAL_HOST):
    validate_source(url, approved_host)
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        chunks = [
            json.loads(row[0]) for row in connection.execute(
                "SELECT payload FROM chunks WHERE url=? AND tier=1 ORDER BY id", (url,)
            )
        ]
    if not chunks or any(chunk["product"] not in {"savings", "fixed-deposit"} for chunk in chunks):
        raise ValueError("Choose an ingested Tier 1 savings or fixed-deposit source")
    fingerprint = WordHashEmbedder().fingerprint
    return {
        "source": url,
        "manifest": {
            "id": snapshot_id(url, fingerprint, chunks),
            "index_name": index_name(fingerprint["model"], fingerprint["dimension"]),
            "embedding": fingerprint, "metric": "cosine", "status": "ready",
            "created_at": max(chunk["crawled_at"] for chunk in chunks),
        },
        "chunks": chunks,
    }


class LiveSnapshot:
    def __init__(self, payload, *, approved_host=CANONICAL_HOST):
        manifest, chunks = payload["manifest"], payload["chunks"]
        source = payload["source"]
        validate_source(source, approved_host)
        if not chunks or manifest["id"] != snapshot_id(source, manifest["embedding"], chunks):
            raise ValueError("Snapshot content does not match its manifest")
        prefix = chunk_prefix(source)
        if any(chunk["url"] != source or chunk["tier"] != 1 or chunk["lang"] != "en"
               or not re.fullmatch(re.escape(prefix) + r"[1-9][0-9]*", chunk["id"])
               or chunk["product"] not in {"savings", "fixed-deposit"} for chunk in chunks):
            raise ValueError("Snapshot contains unsupported or mismatched passages")
        self.chunks = {chunk["id"]: chunk for chunk in chunks}
        self.manifest = manifest
        self.index = HybridIndex(
            manifest,
            [Passage(chunk["id"], chunk["text"], chunk["product"], chunk["tier"]) for chunk in chunks],
            WordHashEmbedder(), min_dense_similarity=0.25,
        )

    @classmethod
    def load(cls, path=SNAPSHOT):
        return cls(json.loads(in_data(path).read_text(encoding="utf-8")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Exact canonical URL from the local crawl")
    args = parser.parse_args()
    try:
        payload = build_snapshot(in_data(DATABASE), args.url)
        LiveSnapshot(payload)
        target = in_data(SNAPSHOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Write beside the destination so readers can only observe a complete snapshot.
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            try:
                json.dump(payload, handle, ensure_ascii=False)
                handle.close()
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Snapshot build failed: {error}\n")
    print(json.dumps({
        "snapshot_id": payload["manifest"]["id"], "index": payload["manifest"]["index_name"],
        "chunks": len(payload["chunks"]), "source": args.url,
    }))


if __name__ == "__main__":
    main()
