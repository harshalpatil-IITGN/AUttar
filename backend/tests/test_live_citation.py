"""Gate 3 contract and evidence tests on a synthetic local SQLite source."""

import json

from fastapi.testclient import TestClient
import pytest

from backend.app.adapters.storage.sqlite_crawl import CrawlStore
from backend.app.domain.live_answer import answer_query, verify_excerpt
from backend.app.domain.live_snapshot import LiveSnapshot, build_snapshot
from backend.app.index_contract import chunk_prefix
from backend.app.main import create_app

from test_contract import assert_schema

HOST = "au-example.invalid"
URL = f"https://{HOST}/savings"
EXCERPT = "The synthetic account comes with a fixture debit card for imaginary purchases."
QUESTION = "What does AU say about debit card?"


@pytest.fixture
def snapshot_payload(tmp_path):
    file = tmp_path / "fixture.db"
    with CrawlStore(file) as store:
        store.save(URL, URL, {}, EXCERPT, [{
            "id": chunk_prefix(URL) + "1", "url": URL, "title": "Synthetic savings account",
            "section_anchor": "fixture-card", "text": EXCERPT, "product": "savings",
            "page_type": "product", "tier": 1, "lang": "en",
            "content_hash": "0" * 64, "effective_date": None, "crawled_at": "2026-12-13T00:00:00Z",
        }])
    return build_snapshot(file, URL, approved_host=HOST)


def test_gate3_sse_joins_exact_excerpt_and_canonical_citation(snapshot_payload):
    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    response = TestClient(create_app(snapshot)).post("/v1/chat", json={"message": QUESTION})
    assert response.status_code == 200
    assert response.headers["x-auttar-snapshot"] == snapshot_payload["manifest"]["id"]
    assert response.headers["x-auttar-model-config"] == "word-hash:1"
    frames = []
    for frame in response.text.strip().split("\n\n"):
        event_line, data_line = frame.splitlines()
        record = {"event": event_line.removeprefix("event: "), "data": json.loads(data_line[6:])}
        assert_schema(record, "chat-stream.schema.json")
        frames.append(record)
    assert [record["event"] for record in frames] == [
        "status", "status", "answer", "sources", "followups", "done"
    ]
    assert frames[1]["data"]["stage"] == "verified"
    answer = frames[2]["data"]
    source, = frames[3]["data"]["sources"]
    assert answer["path"] == "ANSWER"
    assert answer["claims"] == [{"text": EXCERPT, "source_ids": [source["id"]]}]
    assert source["url"] == URL and source["section_anchor"] == "fixture-card"
    assert not verify_excerpt(snapshot.chunks[source["id"]], "The account offers a different card.")


@pytest.mark.parametrize("question", [
    "What does AU say about lounge access?", "What does AU say about interest rates?",
    "What does AU say about debit card? My PIN is 1234",
])
def test_missing_evidence_or_sensitive_input_refuses(snapshot_payload, question, monkeypatch):
    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    if "1234" in question:
        def fail_if_called(*args, **kwargs):
            pytest.fail("PII reached retrieval")
        monkeypatch.setattr(snapshot.index, "search", fail_if_called)
    answer, sources = answer_query(snapshot, question, "en")
    assert answer["path"] == "CANNOT_FIND" and answer["claims"] == [] and sources == []


def test_changes_to_snapshot_passages_are_detected(snapshot_payload):
    snapshot_payload["chunks"][0]["text"] = "Changed synthetic passage."
    with pytest.raises(ValueError, match="does not match"):
        LiveSnapshot(snapshot_payload, approved_host=HOST)
