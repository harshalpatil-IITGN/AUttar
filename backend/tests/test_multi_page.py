"""Validate that each excerpt stays attached to its own page in a pinned snapshot."""

import json
from hashlib import sha256

from fastapi.testclient import TestClient
import pytest

from backend.app.adapters.storage.sqlite_crawl import CrawlStore
from backend.app.domain.live_snapshot import LiveSnapshot, build_snapshot, snapshot_id
from backend.app.index_contract import chunk_prefix
from backend.app.main import create_app

from test_contract import assert_schema

HOST = "au-example.invalid"


def prepare(tmp_path, count=2):
    database = tmp_path / "fixture.db"
    urls = [f"https://{HOST}/savings-{letter}" for letter in "abcd"[:count]]
    with CrawlStore(database) as store:
        for letter, url in zip("abcd"[:count], urls, strict=True):
            text = f"The fictional {letter} account includes a debit card for imaginary purchases."
            chunk = {
                "id": chunk_prefix(url) + "1", "url": url, "title": f"Fictional account {letter}",
                "section_anchor": "card", "text": text, "product": "savings", "page_type": "product",
                "tier": 1, "lang": "en", "content_hash": sha256(text.encode()).hexdigest(), "effective_date": None,
                "crawled_at": "2026-12-13T00:00:00Z",
            }
            store.save(url, url, {}, text, [chunk])
    return database, urls


def frames(response):
    records = {}
    for frame in response.text.strip().split("\n\n"):
        name, value = frame.splitlines()
        item = {"event": name[7:], "data": json.loads(value[6:])}
        assert_schema(item, "chat-stream.schema.json")
        records[item["event"]] = item["data"]
    return records


def test_multiple_pages_keep_own_source_ids(tmp_path):
    database, urls = prepare(tmp_path)
    payload = build_snapshot(database, urls[::-1], approved_host=HOST)
    assert payload["source"] == urls
    assert build_snapshot(database, urls, approved_host=HOST)["manifest"]["id"] == payload["manifest"]["id"]
    snapshot = LiveSnapshot(payload, approved_host=HOST)
    response = TestClient(create_app(snapshot)).post("/v1/chat", json={"message": "Tell me about debit card."})
    result = frames(response)
    assert result["answer"]["path"] == "ANSWER"
    assert len(result["answer"]["claims"]) == len(result["sources"]["sources"]) == 2
    sources = {source["id"]: source["url"] for source in result["sources"]["sources"]}
    for claim in result["answer"]["claims"]:
        letter = "a" if "fictional a account" in claim["text"] else "b"
        assert sources[claim["source_ids"][0]] == f"https://{HOST}/savings-{letter}"


def test_many_matching_pages_return_neutral_cited_options(tmp_path):
    database, urls = prepare(tmp_path, 4)
    snapshot = LiveSnapshot(build_snapshot(database, urls, approved_host=HOST), approved_host=HOST)
    response = TestClient(create_app(snapshot)).post("/v1/chat", json={"message": "Tell me about debit card."})
    result = frames(response)
    assert result["answer"]["path"] == "CLARIFY"
    assert result["answer"]["claims"] == []
    assert len(result["answer"]["options"]) == 4


def test_missing_page_prevents_build(tmp_path):
    database, urls = prepare(tmp_path)
    with pytest.raises(ValueError, match="Every selected source"):
        build_snapshot(database, [*urls, f"https://{HOST}/missing"], approved_host=HOST)


def test_mismatched_prefix_cannot_hide_in_a_recomputed_manifest(tmp_path):
    database, urls = prepare(tmp_path)
    payload = build_snapshot(database, urls, approved_host=HOST)
    payload["chunks"][1]["id"] = chunk_prefix(urls[0]) + "2"
    payload["manifest"]["id"] = snapshot_id(payload["source"], payload["manifest"]["embedding"], payload["chunks"])
    with pytest.raises(ValueError, match="mismatched"):
        LiveSnapshot(payload, approved_host=HOST)
