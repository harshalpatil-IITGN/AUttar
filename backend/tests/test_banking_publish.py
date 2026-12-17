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


def test_console_host_url_and_bare_host_match_same_ready_index(monkeypatch):
    from scripts import publish_snapshot as publish
    host = 'synthetic.svc.example.pinecone.io'
    index = {'host': host, 'status': {'ready': True}, 'schema': {'fields': {
        'chunk_text': {'embed': {'model': 'multilingual-e5-large'}}}}}
    monkeypatch.setattr(publish, 'pinecone_request', lambda *args: index)
    for configured in [host, 'https://' + host + '/']:
        monkeypatch.setattr(publish, 'dotenv_values', lambda *args, **kwargs: {
            'PINECONE_API_KEY': 'synthetic-key', 'PINECONE_INDEX_HOST': configured})
        assert publish.pinecone_settings() == (host, 'synthetic-key')


def test_invalid_host_is_rejected_before_sending_key(monkeypatch):
    import pytest
    from scripts import publish_snapshot as publish
    def forbidden(*args):
        raise AssertionError('Credential must not be sent for an invalid configured host')
    monkeypatch.setattr(publish, 'pinecone_request', forbidden)
    for host in ['http://synthetic.pinecone.io', 'https://localhost',
                 'https://synthetic.pinecone.io/other', 'https://evil.invalid/?synthetic.pinecone.io']:
        monkeypatch.setattr(publish, 'dotenv_values', lambda *args, **kwargs: {
            'PINECONE_API_KEY': 'synthetic-key', 'PINECONE_INDEX_HOST': host})
        with pytest.raises(ValueError):
            publish.pinecone_settings()


def test_sync_reports_completed_batches_and_eta(tmp_path, monkeypatch, capsys):
    indexed = {}
    def transport(host, key, method, path, body=None):
        if method == 'GET':
            return {'record_count': len(indexed)}
        indexed.update((r['_id'], r) for r in body['documents'])
    monkeypatch.setattr(publish_snapshot, 'pinecone_request', transport)
    chunks = [{'id': str(i), 'url': 'https://www.au.bank.in/page', 'text': 'Public text'} for i in range(41)]
    with CrawlStore(tmp_path / 'test.db') as store:
        publish_snapshot.sync_banking_index(store, {'chunks': chunks}, 'example', 'fake')
    output = capsys.readouterr().out
    assert 'Upsert batch 1/2: 40/41' in output
    assert 'Upsert batch 2/2: 41/41' in output
    assert 'estimated upsert time remaining' in output
    assert 'Verified 41 visible records' in output
