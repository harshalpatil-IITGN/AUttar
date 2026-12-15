"""Build and reopen a versioned local snapshot of one approved AU product page."""

import argparse
from hashlib import blake2b, sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from backend.app.adapters.ollama import OllamaClient, OllamaEmbedder, OllamaError, OllamaSettings
from backend.app.domain.retrieval import HybridIndex, Passage, tokens
from backend.app.index_contract import chunk_prefix, index_name

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
DATABASE = DATA / "auttar.db"
SNAPSHOT = DATA / "gate3" / "snapshot.json"
OLLAMA_SNAPSHOT = SNAPSHOT.with_name("ollama_snapshot.json")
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


def snapshot_id(source, fingerprint, chunks, vectors=None):
    content = [source, fingerprint, chunks]
    if vectors is not None:
        content.append(vectors)
    payload = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return "gate3-" + sha256(payload.encode("utf-8")).hexdigest()


def build_snapshot(database: Path, url: str | list[str], *, approved_host=CANONICAL_HOST, client=None):
    urls = sorted(set([url] if isinstance(url, str) else url))
    if not urls or len(urls) > 10:
        raise ValueError("Select between one and ten source URLs")
    for source in urls:
        validate_source(source, approved_host)
    chunks = []
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        for source in urls:
            pages = [json.loads(row[0]) for row in connection.execute(
                "SELECT payload FROM chunks WHERE url=? AND tier=1 ORDER BY id", (source,),
            )]
            if not pages:
                raise ValueError("Every selected source must have ingested Tier 1 chunks")
            chunks.extend(pages)
    url = urls[0] if len(urls) == 1 else urls
    if not chunks or any(chunk["product"] not in {"savings", "fixed-deposit"} or chunk["lang"] != "en"
                         for chunk in chunks):
        raise ValueError("Choose an ingested English Tier 1 savings or fixed-deposit source")
    fingerprint = WordHashEmbedder().fingerprint
    vectors = None
    if client is not None:
        digest = client.model_digest(client.settings.embedding)
        vectors = []
        for offset in range(0, len(chunks), 8):
            vectors.extend(client.embeddings([chunk["text"] for chunk in chunks[offset:offset + 8]]))
        if client.model_digest(client.settings.embedding) != digest:
            raise OllamaError("The embedding model changed during the build. Restart the build.")
        fingerprint = OllamaEmbedder(client, len(vectors[0]), digest).fingerprint
    return {
        "source": url,
        **({"vectors": vectors} if vectors is not None else {}),
        "manifest": {
            "id": snapshot_id(url, fingerprint, chunks, vectors),
            "index_name": index_name(fingerprint["model"], fingerprint["dimension"]),
            "embedding": fingerprint, "metric": "cosine", "status": "ready",
            "created_at": max(chunk["crawled_at"] for chunk in chunks),
        },
        "chunks": chunks,
    }


class LiveSnapshot:
    def __init__(self, payload, *, approved_host=CANONICAL_HOST, client=None):
        manifest, chunks = payload["manifest"], payload["chunks"]
        source = payload["source"]
        urls = [source] if isinstance(source, str) else source
        if not isinstance(urls, list) or not 1 <= len(urls) <= 10 or len(set(urls)) != len(urls):
            raise ValueError("Invalid snapshot source list")
        for url in urls:
            validate_source(url, approved_host)
        vectors = payload.get("vectors")
        if not chunks or manifest["id"] != snapshot_id(source, manifest["embedding"], chunks, vectors):
            raise ValueError("Snapshot content does not match its manifest")
        if any(chunk["url"] not in urls or chunk["tier"] != 1 or chunk["lang"] != "en"
               or not re.fullmatch(re.escape(chunk_prefix(chunk["url"])) + r"[1-9][0-9]*", chunk["id"])
               or chunk["product"] not in {"savings", "fixed-deposit"} for chunk in chunks):
            raise ValueError("Snapshot contains unsupported or mismatched passages")
        if {chunk["url"] for chunk in chunks} != set(urls):
            raise ValueError("Snapshot has no passages for one of its declared sources")
        self.chunks = {chunk["id"]: chunk for chunk in chunks}
        self.manifest = manifest
        embedder = WordHashEmbedder()
        if client is not None:
            if vectors is None:
                raise ValueError("Build an Ollama snapshot before starting the Ollama API")
            embedder = OllamaEmbedder(client, manifest["embedding"]["dimension"])
        self.index = HybridIndex(
            manifest,
            [Passage(chunk["id"], chunk["text"], chunk["product"], chunk["tier"]) for chunk in chunks],
            embedder, min_dense_similarity=0.25, vectors=vectors,
        )

    @classmethod
    def load(cls, path=None, *, client=None):
        path = path or (OLLAMA_SNAPSHOT if client is not None else SNAPSHOT)
        if not path.is_file():
            raise ValueError(f"Build the local snapshot first: {path.relative_to(ROOT)}")
        return cls(json.loads(in_data(path).read_text(encoding="utf-8")), client=client)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, action="append",
                        help="Exact canonical URL from the local crawl; repeat for multiple pages")
    parser.add_argument("--ollama", action="store_true", help="Build an Ollama embedding snapshot")
    args = parser.parse_args()
    try:
        client = None
        if args.ollama:
            settings = OllamaSettings.load()
            if settings is None:
                raise ValueError("Set AUTTAR_OLLAMA_URL or enable the local .env configuration")
            client = OllamaClient(settings)
        payload = build_snapshot(in_data(DATABASE), args.url, client=client)
        LiveSnapshot(payload, client=client)
        target = in_data(OLLAMA_SNAPSHOT if client is not None else SNAPSHOT)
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
    except (OSError, ValueError, sqlite3.Error, OllamaError) as error:
        parser.exit(1, f"Snapshot build failed: {error}\n")
    print(json.dumps({
        "snapshot_id": payload["manifest"]["id"], "index": payload["manifest"]["index_name"],
        "chunks": len(payload["chunks"]), "source": args.url,
    }))


if __name__ == "__main__":
    main()
