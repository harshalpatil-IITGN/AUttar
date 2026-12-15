"""Synthetic fixtures for the read-only chunk QA report. No crawl data or network."""

import hashlib
import json
import sqlite3

from jsonschema import ValidationError
import pytest

from backend.app.adapters.storage.sqlite_crawl import SCHEMA
from backend.app.index_contract import chunk_prefix
from backend.app.ingestion import chunk_qa

from test_contract import assert_schema

SAVINGS = "https://au-example.invalid/savings"
DEPOSIT = "https://au-example.invalid/fixed-deposit"
SYNTHETIC = ("Synthetic QA fixture text, not AU content. It stands in for a crawled passage "
             "about a sample savings account so the report has enough words to count.")


def chunk(url, number, **changes):
    payload = {
        "id": f"{chunk_prefix(url)}{number}", "url": url, "title": "Synthetic fixture page",
        "section_anchor": f"section-{number}", "text": SYNTHETIC,
        "product": "savings" if url == SAVINGS else "fixed-deposit", "page_type": "product",
        "tier": 1 if url == SAVINGS else 2, "lang": "en",
        "content_hash": hashlib.sha256(url.encode()).hexdigest(), "effective_date": None,
        "crawled_at": "2026-12-15T06:30:00+00:00",
    }
    return {**payload, **changes}


def make_db(path, rows):
    """rows: payload dicts (stored under their own id/url/tier) or (id, url, tier, raw) tuples."""
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)  # same tables and columns as the ingestion store
        db.executemany("INSERT INTO chunks(id, url, tier, payload) VALUES (?, ?, ?, ?)", [
            row if isinstance(row, tuple)
            else (row["id"], row["url"], row["tier"], json.dumps(row))
            for row in rows
        ])
    db.close()
    return path


def run(capsys, path, *extra):
    code = chunk_qa.main(["--db", str(path), *extra])
    out, err = capsys.readouterr()
    return code, (json.loads(out) if out else None), err


def clean_rows():
    return [chunk(SAVINGS, 1), chunk(SAVINGS, 2), chunk(DEPOSIT, 1)]


def test_clean_fixture_counts_products_and_tiers(tmp_path, capsys):
    for row in clean_rows():
        assert_schema(row, "chunk.schema.json")  # the fixture itself honours the contract
    code, report, _ = run(capsys, make_db(tmp_path / "clean.db", clean_rows()))
    assert code == 0
    assert report["status"] == "ok"
    assert report["total_chunks"] == 3
    assert report["by_product"] == {"fixed-deposit": 1, "savings": 2}
    assert report["by_tier"] == {"1": 2, "2": 1}
    assert report["error_count"] == 0 and report["errors"] == {}
    assert report["warning_count"] == 0 and report["warnings"] == {}


def test_wrong_url_prefix_fails(tmp_path, capsys):
    wrong = chunk(SAVINGS, 3, id=f"{chunk_prefix(DEPOSIT)}3")
    code, report, _ = run(capsys, make_db(tmp_path / "prefix.db", [*clean_rows(), wrong]))
    assert code == 1
    assert report["status"] == "failed"
    assert report["errors"]["id_prefix_mismatch"]["items"] == [{"row_id": wrong["id"]}]


def test_bad_ordinal_fails(tmp_path, capsys):
    zero = chunk(SAVINGS, 0)
    code, report, _ = run(capsys, make_db(tmp_path / "ordinal.db", [zero]))
    assert code == 1
    assert report["errors"]["bad_chunk_id"]["items"] == [{"row_id": zero["id"]}]
    assert report["errors"]["schema_violation"]["items"] == [{"row_id": zero["id"], "fields": ["id"]}]


def test_repeated_payload_id_and_row_mismatch_fail(tmp_path, capsys):
    first = chunk(SAVINGS, 1)
    copy_row = (f"{chunk_prefix(SAVINGS)}9", SAVINGS, 1, json.dumps(first))  # row 9 holds chunk 1's payload
    tier_row = chunk(DEPOSIT, 1)
    tier_tuple = (tier_row["id"], DEPOSIT, 3, json.dumps(tier_row))  # row says tier 3, payload says 2
    code, report, _ = run(capsys, make_db(tmp_path / "dup.db", [first, copy_row, tier_tuple]))
    assert code == 1
    assert report["errors"]["duplicate_payload_id"]["items"] == [
        {"payload_id": first["id"], "row_ids": sorted([first["id"], copy_row[0]])}
    ]
    assert {"row_id": copy_row[0], "fields": ["id"]} in report["errors"]["row_mismatch"]["items"]
    assert {"row_id": tier_row["id"], "fields": ["tier"]} in report["errors"]["row_mismatch"]["items"]


def test_blank_anchor_is_only_a_warning(tmp_path, capsys):
    blank = chunk(SAVINGS, 3, section_anchor="")
    code, report, _ = run(capsys, make_db(tmp_path / "anchor.db", [*clean_rows(), blank]))
    assert code == 0
    assert report["status"] == "ok"
    assert report["warnings"] == {"missing_section_anchor": {"count": 1, "items": [{"row_id": blank["id"]}]}}


def test_short_text_is_a_warning_with_a_documented_threshold(tmp_path, capsys):
    short = chunk(SAVINGS, 3, text="Synthetic stub heading only.")
    code, report, _ = run(capsys, make_db(tmp_path / "short.db", [*clean_rows(), short]))
    assert code == 0
    assert report["short_text_threshold_words"] == chunk_qa.SHORT_WORDS
    assert report["warnings"]["short_text"]["items"] == [{"row_id": short["id"]}]


def test_invalid_rows_are_counted_and_checking_continues(tmp_path, capsys):
    broken_json = (f"{chunk_prefix(SAVINGS)}7", SAVINGS, 1, "{not json")
    off_schema = chunk(SAVINGS, 8, page_type="blog", tier=True, extra="field")
    rows = [*clean_rows(), broken_json, (off_schema["id"], SAVINGS, 1, json.dumps(off_schema))]
    code, report, _ = run(capsys, make_db(tmp_path / "invalid.db", rows))
    assert code == 1
    assert report["total_chunks"] == 5
    assert report["errors"]["invalid_json"]["items"] == [{"row_id": broken_json[0]}]
    assert report["errors"]["schema_violation"]["items"] == [
        {"row_id": off_schema["id"], "fields": ["extra", "page_type", "tier"]}
    ]
    assert report["by_product"] == {"(unreadable)": 1, "fixed-deposit": 1, "savings": 3}


@pytest.mark.parametrize("changes", [
    {}, {"tier": 4}, {"tier": True}, {"lang": "fr"}, {"text": ""}, {"url": "http://au-example.invalid/x"},
    {"effective_date": "2026-13-01"}, {"effective_date": "2026-12-01"}, {"crawled_at": "yesterday"},
    {"crawled_at": "2026-12-15T06:30:00Z"}, {"content_hash": "abc"}, {"page_type": "fee"}, {"extra": 1},
])
def test_standard_library_check_agrees_with_jsonschema(changes):
    payload = {**chunk(SAVINGS, 1), **changes}
    try:
        assert_schema(payload, "chunk.schema.json")
        expected = True
    except ValidationError:
        expected = False
    assert chunk_qa._valid(payload, chunk_qa.load_schema()) is expected


def test_report_has_no_passage_text_and_leaves_the_file_unchanged(tmp_path, capsys):
    path = make_db(tmp_path / "private.db", [*clean_rows(), chunk(SAVINGS, 3, section_anchor="")])
    before = path.read_bytes()
    code = chunk_qa.main(["--db", str(path), "--max-ids", "0"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Synthetic QA fixture" not in out and "Synthetic fixture page" not in out
    assert path.read_bytes() == before


def test_max_ids_limits_listed_items_but_not_counts(tmp_path, capsys):
    rows = [chunk(SAVINGS, n, section_anchor="") for n in range(1, 6)]
    code, report, _ = run(capsys, make_db(tmp_path / "many.db", rows), "--max-ids", "2")
    assert code == 0
    assert report["warnings"]["missing_section_anchor"]["count"] == 5
    assert len(report["warnings"]["missing_section_anchor"]["items"]) == 2


def test_missing_file_is_a_readable_error(tmp_path, capsys):
    code, report, err = run(capsys, tmp_path / "absent.db")
    assert code == 2 and report is None
    assert "database file not found" in err
    assert not (tmp_path / "absent.db").exists()  # read-only mode never creates the file


def test_missing_chunks_table_is_a_readable_error(tmp_path, capsys):
    path = tmp_path / "empty.db"
    sqlite3.connect(path).close()
    code, _, err = run(capsys, path)
    assert code == 2 and "no chunks table" in err


def test_non_sqlite_file_is_a_readable_error(tmp_path, capsys):
    path = tmp_path / "notes.db"
    path.write_text("synthetic text, not a database", encoding="utf-8")
    code, _, err = run(capsys, path)
    assert code == 2 and "cannot read database" in err
