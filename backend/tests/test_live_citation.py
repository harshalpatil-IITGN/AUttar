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

@pytest.mark.parametrize("secret", [
    "OTP 987654", "PIN 1928", "CVV 742", "card number 0000 1111 2222 3333",
    "account number 000-111-222-333", "aadhaar १२३४ ५६७८ ९०१२",
    "email fixture-person@example.invalid", "PIN １２\u200b３４",
])
def test_gate4_sensitive_input_refuses_before_retrieval(snapshot_payload, monkeypatch, caplog, secret):
    from backend.app.guardrails.mask import mask_question

    masked = mask_question(secret)
    assert masked.sensitive and "[MASKED]" in masked.text
    assert not any(char.isdecimal() for char in masked.text)
    assert "example.invalid" not in masked.text

    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    def fail_if_called(*args, **kwargs):
        pytest.fail("Sensitive request reached retrieval")
    monkeypatch.setattr(snapshot.index, "search", fail_if_called)
    client = TestClient(create_app(snapshot))
    response = client.post("/v1/chat", json={"message": f"{QUESTION} {secret}"})
    assert response.status_code == 200
    assert "CANNOT_FIND" in response.text
    assert secret not in response.text and secret not in caplog.text


def test_gate4_answer_failure_does_not_reveal_exception_text(snapshot_payload, monkeypatch, caplog):
    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    private = "synthetic-provider-private-123456"

    def fail(*args, **kwargs):
        raise RuntimeError(private)

    monkeypatch.setattr(snapshot.index, "search", fail)
    response = TestClient(create_app(snapshot)).post("/v1/chat", json={"message": QUESTION})
    assert response.status_code == 200
    assert [line for line in response.text.splitlines() if line.startswith("event: ")] == [
        "event: status", "event: done",
    ]
    assert "answer_unavailable" in response.text
    assert private not in response.text and private not in caplog.text


def test_gate4_request_validation_does_not_echo_input(snapshot_payload, caplog):
    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    secret = "fixture-email@example.invalid PIN 8563"
    response = TestClient(create_app(snapshot)).post(
        "/v1/chat", json={"message": secret, "locale": "invalid"},
    )
    assert response.status_code == 422
    assert response.json() == {"fixture": False, "code": "invalid_request"}
    assert secret not in response.text and secret not in caplog.text


def test_gate4_exact_source_number_without_review_is_not_revealed(snapshot_payload):
    from backend.app.domain.live_snapshot import snapshot_id

    chunk, = snapshot_payload["chunks"]
    chunk["text"] = "This synthetic debit card gives a reward of 7% on imaginary purchases."
    meta = snapshot_payload["manifest"]
    meta["id"] = snapshot_id(snapshot_payload["source"], meta["embedding"], [chunk])
    snapshot = LiveSnapshot(snapshot_payload, approved_host=HOST)
    assert not verify_excerpt(chunk, chunk["text"])
    answer, sources = answer_query(snapshot, QUESTION, "en")
    assert answer["path"] == "CANNOT_FIND" and sources == []
