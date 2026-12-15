import json

import pytest

from eval.run import check_case, load_dataset, parse_sse

URL = "https://au-example.invalid/savings"
CASE = {"id": "t1", "category": "simple", "language": "en", "question": "q",
        "mock_path": "ANSWER", "expected_path": "ANSWER",
        "expected_source_urls": [URL], "notes": "test"}


def good_events():
    source = {"id": "abc#1", "url": URL, "title": "Fixture savings account"}
    return [
        ("status", {"state": "checking_sources"}),
        ("status", {"state": "verified"}),
        ("answer", {"path": "ANSWER", "claims": [{"text": "x", "source_ids": ["abc#1"]}]}),
        ("sources", {"sources": [source]}),
        ("followups", {"followups": []}),
        ("done", {"outcome": "ok"}),
    ]


def test_valid_result_passes():
    assert check_case(CASE, good_events()) == []


def test_wrong_citation_is_caught():
    events = good_events()
    events[2][1]["claims"][0]["source_ids"] = ["missing#9"]
    assert any("unknown source" in e for e in check_case(CASE, events))


def test_missing_citation_is_caught():
    events = good_events()
    events[2][1]["claims"][0]["source_ids"] = []
    assert any("no source_ids" in e for e in check_case(CASE, events))


def test_refusal_with_claims_fails():
    case = {**CASE, "expected_path": "CANNOT_FIND", "expected_source_urls": [URL]}
    events = good_events()
    events[2][1]["path"] = "CANNOT_FIND"
    assert any("refusal" in e for e in check_case(case, events))


def test_parse_sse_reads_events():
    text = 'event: status\ndata: {"state": "checking_sources"}\n\nevent: done\ndata: {"outcome": "ok"}\n\n'
    assert [name for name, _ in parse_sse(text)] == ["status", "done"]


def test_repeated_ids_are_rejected(tmp_path):
    path = tmp_path / "dev.jsonl"
    path.write_text("\n".join([json.dumps(CASE), json.dumps(CASE)]), encoding="utf-8")
    with pytest.raises(ValueError, match="repeated id"):
        load_dataset(path)