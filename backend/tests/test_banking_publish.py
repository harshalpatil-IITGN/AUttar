from backend.app.adapters.storage.sqlite_crawl import CrawlStore
from scripts import publish_snapshot


def test_banking_sync_resumes_and_replaces_only_changed_records(tmp_path, monkeypatch):
    indexed = {}
    writes = []

    def transport(host, key, method, path, body=None):
        assert path.startswith("/namespaces/banking")
        if method == "GET":
            return {"record_count": len(indexed)}
        writes.append(body)
        if path.endswith("/upsert"):
            indexed.update((record["_id"], record) for record in body["documents"])
        else:
            for chunk_id in body["ids"]:
                del indexed[chunk_id]

    monkeypatch.setattr(publish_snapshot, "pinecone_request", transport)
    base = "https://www.au.bank.in"
    chunks = [{"id": id_, "text": text, "url": base + "/" + id_} for id_, text in
              (("keep", "Keep this text"), ("change", "Old text"), ("remove", "Remove this"))]
    with CrawlStore(tmp_path / "auttar.db") as store:
        publish_snapshot.sync_banking_index(store, {"chunks": chunks}, "example", "key")
        writes.clear()
        changed = {"chunks": [chunks[0], {**chunks[1], "text": "Updated text"}]}
        publish_snapshot.sync_banking_index(store, changed, "example", "key")
        assert [record["_id"] for record in writes[0]["documents"]] == ["change"]
        assert writes[1] == {"ids": ["remove"]}
        writes.clear()
        publish_snapshot.sync_banking_index(store, changed, "example", "key")
        assert writes == []
        assert set(indexed) == {"keep", "change"}
