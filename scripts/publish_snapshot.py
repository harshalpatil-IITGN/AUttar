"""Build, publish, and search the Pinecone E5 snapshot."""

import argparse
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
import os
from math import isfinite
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import monotonic, sleep

from dotenv import dotenv_values

from backend.app.adapters.storage.sqlite_crawl import CrawlStore, now
from backend.app.domain.live_snapshot import OLLAMA_SNAPSHOT, ROOT, in_data, snapshot_id
from backend.app.guardrails.mask import mask_question
from backend.app.ingestion.scope import UnsafeURL

E5_SNAPSHOT = OLLAMA_SNAPSHOT.with_name("pinecone_e5_snapshot.json")
E5_MODEL = "multilingual-e5-large"
E5_INDEX = "auttar-multilingual-e5-large-1024d"
TEXT_FIELD = "chunk_text"
BANKING_NAMESPACE = "banking"


def banking_namespace(value):
    return isinstance(value, str) and bool(re.fullmatch(r'banking(?:-[a-z0-9-]{1,40})?', value))


def load_ollama_snapshot():
    raw = in_data(OLLAMA_SNAPSHOT).read_bytes()
    payload = json.loads(raw)
    manifest = payload["manifest"]
    chunks, vectors = payload["chunks"], payload["vectors"]
    embedding = manifest["embedding"]
    if (manifest["index_name"] != "auttar-bge-m3-1024d" or embedding["model"] != "bge-m3"
            or embedding["dimension"] != 1024 or manifest["metric"] != "cosine"):
        raise ValueError("Expected the 1024-dimensional BGE-M3 cosine snapshot.")
    if not chunks or len(chunks) != len(vectors) or len({c["id"] for c in chunks}) != len(chunks):
        raise ValueError("Expected one vector per unique chunk ID.")
    if any(len(v) != 1024 or not all(map(isfinite, v)) for v in vectors):
        raise ValueError("Each vector must contain 1024 finite values.")
    if snapshot_id(payload["source"], embedding, chunks, vectors) != manifest["id"]:
        raise ValueError("Snapshot content does not match its manifest.")
    return payload


def build_e5_snapshot():
    local = load_ollama_snapshot()
    write_e5_snapshot(local["source"], local["chunks"])


def write_e5_snapshot(source, chunks, *, banking=False, target=None, namespace=BANKING_NAMESPACE):
    embedding = {
        "provider": "pinecone", "model": E5_MODEL, "dimension": 1024,
        "revision": "managed", "preprocessing": "masked-passage-v1",
    }
    if banking:
        if not banking_namespace(namespace):
            raise ValueError('Invalid banking namespace')
        embedding["corpus"] = namespace
    manifest = {
        "id": snapshot_id(source, embedding, chunks), "index_name": E5_INDEX,
        "embedding": embedding, "metric": "cosine", "created_at": max(chunk["crawled_at"] for chunk in chunks),
    }
    if banking:
        manifest["namespace"] = namespace
    payload = {"manifest": manifest, "source": source, "chunks": chunks}
    target = in_data(target or E5_SNAPSHOT)
    with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            handle.close()
            temporary.replace(target)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)
    print(f"Prepared {len(chunks)} passages in {manifest['id']} for Pinecone embedding.")
    return payload


def load_e5_snapshot(path=None):
    path = path or E5_SNAPSHOT
    if not path.is_file():
        raise ValueError("Run publish-snapshot.ps1 build first.")
    raw = in_data(path).read_bytes()
    data = json.loads(raw)
    manifest = data["manifest"]
    if (manifest["embedding"]["model"] != E5_MODEL or manifest["index_name"] != E5_INDEX
            or manifest.get("namespace") != manifest["embedding"].get("corpus")
            or (manifest.get("namespace") is not None and not banking_namespace(manifest.get("namespace")))
            or snapshot_id(data["source"], manifest["embedding"], data["chunks"]) != manifest["id"]):
        raise ValueError("The E5 snapshot does not match its manifest. Rebuild it.")
    return raw, data


class PineconeRateLimit(RuntimeError):
    pass


def pinecone_request(host, key, method, path, payload=None):
    headers = {"Api-Key": key, "X-Pinecone-Api-Version": "2026-10"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    connection = HTTPSConnection(host, timeout=30)
    try:
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        data = response.read()
        if method == "GET" and response.status == 404:
            return None
        if response.status == 429:
            raise PineconeRateLimit("Pinecone rate or monthly quota reached.")
        if not 200 <= response.status < 300:
            raise RuntimeError(f"Pinecone {method} returned HTTP {response.status}. Check the index and API key.")
        return json.loads(data) if data else None
    finally:
        connection.close()


def pinecone_settings():
    settings = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
    # The Pinecone console copies an HTTPS URL; accept that or a bare hostname.
    host = (settings.get("PINECONE_INDEX_HOST") or "").strip().removeprefix("https://").rstrip("/")
    key = (settings.get("PINECONE_API_KEY") or "").strip()
    if (not re.fullmatch(r"[!-~]+", key)
            or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.pinecone\.io", host)):
        raise ValueError("Fill in PINECONE_API_KEY and the bare PINECONE_INDEX_HOST in .env.")
    index = pinecone_request("api.pinecone.io", key, "GET", f"/indexes/{E5_INDEX}")
    fields = (index or {}).get("schema", {}).get("fields", {})
    field = fields.get(TEXT_FIELD, {})
    if (not index or index.get("host") != host or not index.get("status", {}).get("ready")
            or (field.get("embed") or {}).get("model") != E5_MODEL):
        raise ValueError(f"Expected ready index {E5_INDEX} with a {TEXT_FIELD} field using {E5_MODEL}.")
    return host, key


def pinecone_records(payload):
    return [
        {"_id": chunk["id"], TEXT_FIELD: mask_question(chunk["text"]).text, "url": chunk["url"]}
        for chunk in payload["chunks"]
    ]

def write_pinecone(host, key, path, body):
    for attempt in range(5):
        try:
            pinecone_request(host, key, "POST", path, body)
            return
        except PineconeRateLimit:
            if attempt == 4:
                raise
            print(f"Pinecone rate limit; retrying in {4 * (2 ** attempt)} seconds.", flush=True)
            sleep(4 * (2 ** attempt))


def visible_count(host, key, path):
    info = pinecone_request(host, key, "GET", path)
    return int(info["record_count"]) if info else 0


def verify_count(host, key, path, expected):
    deadline = monotonic() + 90
    count = 0
    while monotonic() < deadline:
        count = visible_count(host, key, path)
        if count == expected:
            print(f"Verified {count} visible records.")
            return
        sleep(3)
    raise RuntimeError(f"Expected {expected} visible records, found {count}. Check the namespace in Pinecone.")


def publish_pinecone(payload, host, key):
    records = pinecone_records(payload)
    path = f"/namespaces/{payload['manifest']['id']}"
    if visible_count(host, key, path) != len(records):
        for start in range(0, len(records), 40):
            write_pinecone(host, key, f"{path}/documents/upsert", {"documents": records[start:start + 40]})
    verify_count(host, key, path, len(records))


def sync_banking_index(store, payload, host, key, *, progress=None):
    records = pinecone_records(payload)
    namespace = payload.get('manifest', {}).get('namespace', BANKING_NAMESPACE)
    if not banking_namespace(namespace):
        raise ValueError('Invalid banking namespace')
    path = f"/namespaces/{namespace}"
    record_owner = host if namespace == BANKING_NAMESPACE else f'{host}/{namespace}'
    known = dict(store.db.execute(
        "SELECT chunk_id,record_hash FROM pinecone_documents WHERE index_host=?", (record_owner,),
    ))
    fingerprints = {
        record["_id"]: sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        for record in records
    }
    count = visible_count(host, key, path)
    # A smaller namespace may be an interrupted write, or someone may have removed records externally.
    # Replaying stable IDs fills holes without creating extra records.
    confirmed = sum(bool(value) for value in known.values())
    changed = [record for record in records if count < confirmed
               or fingerprints[record["_id"]] != known.get(record["_id"])]
    retired = sorted(known.keys() - fingerprints.keys())
    print(f"Pinecone sync will upsert {len(changed):,} records and remove {len(retired):,}.", flush=True)
    started = monotonic()
    total_batches = (len(changed) + 39) // 40
    if progress:
        progress('upsert', 0, len(changed), None, f'{total_batches} upsert batches; {len(retired)} retired records')
    for start in range(0, len(changed), 40):
        batch = changed[start:start + 40]
        with store.db:
            store.db.executemany(
                """INSERT INTO pinecone_documents VALUES (?,?,?) ON CONFLICT(index_host,chunk_id)
                   DO NOTHING""",
                [(record_owner, record["_id"], "") for record in batch],
            )
        write_pinecone(host, key, f"{path}/documents/upsert", {"documents": batch})
        with store.db:
            store.db.executemany(
                "UPDATE pinecone_documents SET record_hash=? WHERE index_host=? AND chunk_id=?",
                [(fingerprints[record["_id"]], record_owner, record["_id"]) for record in batch],
            )
        completed = start + len(batch)
        elapsed = monotonic() - started
        remaining = max(0, round(elapsed * (len(changed) - completed) / completed))
        minutes, seconds = divmod(remaining, 60)
        print(f"Upsert batch {start // 40 + 1}/{total_batches}: {completed:,}/{len(changed):,} "
              f"records; estimated upsert time remaining {minutes}m {seconds:02d}s "
              "(excludes deletion and verification).", flush=True)
        if progress:
            progress('upsert', completed, len(changed), remaining, f'Upsert batch {start // 40 + 1}/{total_batches}')
    for start in range(0, len(retired), 500):
        batch = retired[start:start + 500]
        write_pinecone(host, key, f"{path}/documents/delete", {"ids": batch})
        print(f"Delete batch {start // 500 + 1}/{(len(retired) + 499) // 500}: "
              f"{start + len(batch):,}/{len(retired):,} records.", flush=True)
        if progress:
            progress('delete', start + len(batch), len(retired), None, 'Deleting retired records')
    print("Checking that all expected records are visible in Pinecone...", flush=True)
    if progress:
        progress('verify', 0, len(records), None, 'Verifying the published record count')
    verify_count(host, key, path, len(records))
    with store.db:
        store.db.executemany("DELETE FROM pinecone_documents WHERE index_host=? AND chunk_id=?",
                             [(record_owner, chunk_id) for chunk_id in retired])


def search_pinecone(payload, host, key, question):
    manifest = payload["manifest"]
    namespace = manifest.get("namespace", manifest["id"])
    result = pinecone_request(host, key, "POST", f"/namespaces/{namespace}/documents/search", {
        "top_k": 5,
        "score_by": [{"type": "embed", "fields": [TEXT_FIELD], "query": question}],
    })
    chunks = {chunk["id"]: chunk for chunk in payload["chunks"]}
    for match in result["matches"]:
        chunk = chunks[match["_id"]]
        print(json.dumps({"id": chunk["id"], "url": chunk["url"], "score": match["_score"]}))
    if not result["matches"]:
        print("No matches. Publish this snapshot before searching.")


def s3_options(bucket, profile):
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket):
        raise ValueError("Fill in AUTTAR_S3_BUCKET in .env with the bare bucket name.")
    options = ["--region", "ap-south-1", "--no-cli-pager"]
    if profile:
        options.extend(["--profile", profile])
    return options


def check_s3(bucket, profile):
    if not shutil.which("aws"):
        raise ValueError("Install AWS CLI v2 and authenticate the configured profile.")
    cmd = ["aws", *s3_options(bucket, profile), "s3api", "head-bucket", "--bucket", bucket]
    if match := re.search(r"-(\d{12})-ap-south-1-an$", bucket):
        cmd.extend(["--expected-bucket-owner", match[1]])
    subprocess.run(cmd, check=True)
    print("S3 bucket is accessible with the configured AWS profile.", flush=True)


def archive_s3(raw, snapshot, bucket, profile):
    options = s3_options(bucket, profile)
    key = f"snapshots/{snapshot}/{E5_SNAPSHOT.name}"
    with TemporaryDirectory(prefix="publish-", dir=in_data(E5_SNAPSHOT).parent) as directory:
        source = Path(directory) / E5_SNAPSHOT.name
        restored = Path(directory) / "restored.json"
        source.write_bytes(raw)
        upload = subprocess.run(
            ["aws", *options, "s3api", "put-object", "--bucket", bucket, "--key", key,
             "--body", str(source), "--content-type", "application/json", "--if-none-match", "*"],
            capture_output=True, text=True,
        )
        if upload.returncode and "PreconditionFailed" not in upload.stderr:
            raise RuntimeError(f"S3 upload failed. {upload.stderr.strip()}")
        uri = f"s3://{bucket}/{key}"
        subprocess.run(["aws", *options, "s3", "cp", uri, str(restored), "--only-show-errors"], check=True)
        if sha256(restored.read_bytes()).digest() != sha256(raw).digest():
            raise RuntimeError("The S3 object differs from the verified local snapshot.")
    print(f"Verified SHA-256 after download from {uri}.")
    return uri


def publish_database(database, policy, scope, *, progress=None, namespace=None):
    namespace = namespace or os.environ.get('AUTTAR_PUBLISH_NAMESPACE') or BANKING_NAMESPACE
    with CrawlStore(database) as store:
        chunks = []
        for chunk in store.chunks():
            try:
                url = policy.clean(chunk["url"])
            except UnsafeURL:
                continue
            if url == chunk["url"] and not scope.classify(url).out_of_scope:
                chunks.append(chunk)
        if not chunks:
            raise ValueError("No eligible banking chunks are available in SQLite.")
        candidate = E5_SNAPSHOT.with_name('pinecone_e5_candidate.json')
        payload = write_e5_snapshot(sorted({chunk["url"] for chunk in chunks}), chunks, banking=True, target=candidate, namespace=namespace)
        snapshot = payload["manifest"]["id"]
        raw, built = load_e5_snapshot(candidate)
        if built["manifest"]["id"] != snapshot:
            raise RuntimeError("Another process replaced the local snapshot. Retry publishing.")
        print(f"S3 snapshot size is {len(raw):,} bytes.", flush=True)

        settings = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
        bucket = settings.get("AUTTAR_S3_BUCKET") or ""
        profile = settings.get("AUTTAR_AWS_PROFILE")
        if progress:
            progress('archive', 0, None, None, 'Checking AWS and Pinecone access and archiving candidate')
        check_s3(bucket, profile)
        host, key = pinecone_settings()
        uri = archive_s3(raw, snapshot, bucket, profile)
        # In-place upserts can leave the namespace incomplete after failure.
        # Keep the previous local manifest until count verification succeeds;
        # the persisted marker blocks serving mixed-version answers.
        with store.db:
            store.db.execute('INSERT OR REPLACE INTO corpus_publication_pending VALUES (1,?)', (snapshot,))
        sync_banking_index(store, payload, host, key, progress=progress)
        with store.db:
            store.db.execute(
                """INSERT INTO snapshot_publications(snapshot_id,index_host,indexed_at,s3_uri,record_count)
                   VALUES (?,?,?,?,?)
                   ON CONFLICT(snapshot_id,index_host) DO UPDATE SET
                   indexed_at=excluded.indexed_at,s3_uri=excluded.s3_uri,record_count=excluded.record_count""",
                (snapshot, host, now(), uri, len(chunks)),
            )
        candidate.replace(in_data(E5_SNAPSHOT))
        with store.db:
            store.db.execute('INSERT OR REPLACE INTO corpus_active_snapshot VALUES (1,?)', (snapshot,))
            store.db.execute('DELETE FROM corpus_publication_pending WHERE id=1')
        return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Validate the local snapshot offline.")
    commands.add_parser("check-s3", help="Verify bucket access without uploading.")
    commands.add_parser("check-pinecone", help="Verify Pinecone authentication and index configuration without uploading.")
    commands.add_parser("build", help="Build the E5 passage snapshot from the reviewed local snapshot.")
    commands.add_parser("pinecone", help="Upload passages and verify the namespace count.")
    commands.add_parser("search", help="Enter a question and show matching source URLs.")
    s3 = commands.add_parser("s3", help="Archive the snapshot in S3 and check the restored bytes.")
    s3.add_argument("--bucket", help="Override AUTTAR_S3_BUCKET.")
    s3.add_argument("--profile", help="Override AUTTAR_AWS_PROFILE.")
    args = parser.parse_args()
    try:
        if args.command == "check-pinecone":
            pinecone_settings()
            print("Pinecone authentication and index configuration passed.")
            return
        if args.command == "check-s3":
            settings = dotenv_values(ROOT / ".env", interpolate=False)
            check_s3(settings.get("AUTTAR_S3_BUCKET") or "", settings.get("AUTTAR_AWS_PROFILE"))
            return
        if args.command == "build":
            build_e5_snapshot()
            return
        raw, payload = load_e5_snapshot()
        snapshot = payload["manifest"]["id"]
        print(f"Validated {len(payload['chunks'])} E5 passages in {snapshot}.", flush=True)
        if args.command == "pinecone":
            if banking_namespace(payload["manifest"].get("namespace")):
                raise ValueError("Use crawl.ps1 publish to sync the banking namespace and its SQLite metadata.")
            publish_pinecone(payload, *pinecone_settings())
        elif args.command == "search":
            question = mask_question(input("Question: ").strip())
            if question.sensitive or not question.text:
                raise ValueError("Enter a public banking question without personal details or numbers.")
            search_pinecone(payload, *pinecone_settings(), question.text)
        elif args.command == "s3":
            settings = dotenv_values(ROOT / ".env", interpolate=False)
            archive_s3(raw, snapshot, args.bucket or settings.get("AUTTAR_S3_BUCKET") or "",
                       args.profile or settings.get("AUTTAR_AWS_PROFILE"))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, HTTPException,
            EOFError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Snapshot publishing failed: {error}\n")


if __name__ == "__main__":
    main()
