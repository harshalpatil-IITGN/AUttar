"""Read-only quality report for the chunks table written by Phase 2A ingestion.

Run: python -B -m backend.app.ingestion.chunk_qa --db data/auttar.db

The report holds counts, chunk IDs and issue categories only. Passage text is
read to count words locally and is never printed.

Exit codes: 0 the database was checked and has no integrity errors (warnings
are allowed), 1 at least one invalid row or mismatched ID, 2 the database
cannot be read (missing file, not SQLite, or no usable chunks table).
"""

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
import json
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlsplit

from backend.app.index_contract import chunk_prefix

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "contracts" / "chunk.schema.json"

# A chunk under this many words is flagged for review. The chunker aims for
# 400-500 words, and the crawl already flags whole pages under 70 words
# (config/crawl_scope.yaml short_words). A single chunk under 20 words is about
# one sentence plus its heading path: usually a stub, a navigation fragment or
# a heading with no body, and rarely enough to support a cited answer.
SHORT_WORDS = 20
MAX_IDS = 20

ERRORS = ("invalid_json", "schema_violation", "bad_chunk_id", "id_prefix_mismatch",
          "row_mismatch", "duplicate_payload_id")
WARNINGS = ("missing_section_anchor", "short_text")
REQUIRED_COLUMNS = {"id", "url", "tier", "payload"}

ORDINAL = re.compile(r"[1-9][0-9]*")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2})")


class UnreadableDatabase(Exception):
    """The file cannot be checked at all."""


# ---- Chunk schema check (standard library only) ------------------------------

SUPPORTED_KEYWORDS = {
    "$schema", "title", "description", "type", "properties", "required",
    "additionalProperties", "pattern", "minLength", "enum", "anyOf", "format",
}
TYPES = {
    "object": lambda v: isinstance(v, dict),
    "string": lambda v: isinstance(v, str),
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
}


def load_schema(path: Path = SCHEMA_PATH) -> dict:
    schema = json.loads(path.read_text(encoding="utf-8"))
    _check_keywords(schema)
    return schema


def _check_keywords(schema: dict):
    # Fail loudly if the contract starts using a keyword this checker ignores.
    unknown = set(schema) - SUPPORTED_KEYWORDS
    if unknown:
        raise ValueError(f"chunk schema uses unsupported keywords: {sorted(unknown)}")
    if schema.get("type", "object") not in TYPES:
        raise ValueError(f"chunk schema uses unsupported type: {schema['type']}")
    for child in schema.get("properties", {}).values():
        _check_keywords(child)
    for child in schema.get("anyOf", []):
        _check_keywords(child)


def _same(a, b) -> bool:
    # JSON equality: true is not 1, and 1 equals 1.0.
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    return a == b


def _format_ok(kind: str, value: str) -> bool:
    try:
        if kind == "uri":
            parts = urlsplit(value)
            return bool(parts.scheme and parts.netloc) and not re.search(r"\s", value)
        if kind == "date":
            return bool(DATE.fullmatch(value)) and bool(date.fromisoformat(value))
        if kind == "date-time":
            normalized = re.sub(r"[Zz]$", "+00:00", value)
            return bool(DATE_TIME.fullmatch(value)) and bool(datetime.fromisoformat(normalized))
    except ValueError:
        return False
    return True  # unknown formats are annotations, as in JSON Schema


def _valid(value, schema: dict) -> bool:
    return not _violations(value, schema)


def _violations(value, schema: dict, field: str = "(root)") -> set[str]:
    """Names of top-level fields that break the schema ("(root)" for the object itself)."""
    if "type" in schema and not TYPES[schema["type"]](value):
        return {field}
    if "enum" in schema and not any(_same(value, option) for option in schema["enum"]):
        return {field}
    if "anyOf" in schema and not any(_valid(value, option) for option in schema["anyOf"]):
        return {field}
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            return {field}
        if "pattern" in schema and not re.search(schema["pattern"], value):
            return {field}
        if "format" in schema and not _format_ok(schema["format"], value):
            return {field}
    found = set()
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        found |= {name for name in schema.get("required", []) if name not in value}
        if schema.get("additionalProperties") is False:
            found |= {name for name in value if name not in properties}
        for name, child in properties.items():
            if name in value and _violations(value[name], child, name):
                found.add(name)
    return found


# ---- Database access -----------------------------------------------------------

def read_rows(db_path: Path) -> list[tuple]:
    """Return (id, url, tier, payload) rows in stable ID order, opened read-only."""
    if not db_path.is_file():
        raise UnreadableDatabase(f"database file not found: {db_path}")
    uri = db_path.resolve().as_uri() + "?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as error:
        raise UnreadableDatabase(f"cannot open database: {error}") from error
    try:
        tables = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='chunks'"
        ).fetchone()
        if tables is None:
            raise UnreadableDatabase("the database has no chunks table")
        columns = {row[1] for row in connection.execute("PRAGMA table_info(chunks)")}
        missing = REQUIRED_COLUMNS - columns
        if missing:
            raise UnreadableDatabase(f"the chunks table is missing columns: {sorted(missing)}")
        return connection.execute("SELECT id, url, tier, payload FROM chunks ORDER BY id").fetchall()
    except sqlite3.Error as error:
        raise UnreadableDatabase(f"cannot read database: {error}") from error
    finally:
        connection.close()


# ---- Checks -------------------------------------------------------------------

def check_rows(rows, schema: dict, short_words: int = SHORT_WORDS) -> dict:
    issues = {name: [] for name in (*ERRORS, *WARNINGS)}
    products, tiers = Counter(), Counter()
    payload_rows = defaultdict(list)

    for row_id, row_url, row_tier, raw in rows:
        tiers[str(row_tier)] += 1
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            payload = None
        if not isinstance(payload, dict):
            issues["invalid_json"].append({"row_id": row_id})
            products["(unreadable)"] += 1
            continue
        product = payload.get("product")
        products[product if isinstance(product, str) and product else "(missing)"] += 1

        bad_fields = _violations(payload, schema)
        if bad_fields:
            issues["schema_violation"].append({"row_id": row_id, "fields": sorted(bad_fields)})

        payload_id, payload_url = payload.get("id"), payload.get("url")
        if isinstance(payload_id, str):
            payload_rows[payload_id].append(row_id)
            prefix, hash_sign, ordinal = payload_id.partition("#")
            if not hash_sign or not ORDINAL.fullmatch(ordinal):
                issues["bad_chunk_id"].append({"row_id": row_id})
            elif isinstance(payload_url, str) and prefix + "#" != chunk_prefix(payload_url):
                issues["id_prefix_mismatch"].append({"row_id": row_id})

        mismatched = [
            name for name, stored, given in (
                ("id", row_id, payload_id), ("url", row_url, payload_url), ("tier", row_tier, payload.get("tier")),
            )
            if not _same(stored, given)
        ]
        if mismatched:
            issues["row_mismatch"].append({"row_id": row_id, "fields": mismatched})

        anchor = payload.get("section_anchor")
        if isinstance(anchor, str) and not anchor.strip():
            issues["missing_section_anchor"].append({"row_id": row_id})
        text = payload.get("text")
        if isinstance(text, str) and len(text.split()) < short_words:
            issues["short_text"].append({"row_id": row_id})

    for payload_id, row_ids in sorted(payload_rows.items()):
        if len(row_ids) > 1:
            issues["duplicate_payload_id"].append({"payload_id": payload_id, "row_ids": row_ids})

    return {
        "issues": issues,
        "by_product": dict(sorted(products.items())),
        "by_tier": dict(sorted(tiers.items())),
    }


def build_report(db_path: Path, *, short_words: int = SHORT_WORDS, max_ids: int = MAX_IDS) -> dict:
    rows = read_rows(db_path)
    result = check_rows(rows, load_schema(), short_words)

    def summary(names):
        return {
            name: {"count": len(result["issues"][name]),
                   "items": result["issues"][name][:max_ids] if max_ids else result["issues"][name]}
            for name in names
        }

    errors, warnings = summary(ERRORS), summary(WARNINGS)
    error_count = sum(entry["count"] for entry in errors.values())
    return {
        "database": db_path.name,
        "status": "failed" if error_count else "ok",
        "total_chunks": len(rows),
        "by_product": result["by_product"],
        "by_tier": result["by_tier"],
        "error_count": error_count,
        "warning_count": sum(entry["count"] for entry in warnings.values()),
        "errors": {name: entry for name, entry in errors.items() if entry["count"]},
        "warnings": {name: entry for name, entry in warnings.items() if entry["count"]},
        "short_text_threshold_words": short_words,
    }


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(description="Read-only quality report for crawl chunks in SQLite.")
    cli.add_argument("--db", required=True, type=Path, help="Path to the SQLite file, e.g. data/auttar.db")
    cli.add_argument("--short-words", type=int, default=SHORT_WORDS,
                     help=f"Warn when a chunk has fewer words than this (default {SHORT_WORDS})")
    cli.add_argument("--max-ids", type=int, default=MAX_IDS,
                     help=f"List at most this many items per category; 0 lists all (default {MAX_IDS})")
    args = cli.parse_args(argv)
    if args.short_words < 1 or args.max_ids < 0:
        cli.error("--short-words must be at least 1 and --max-ids at least 0")
    try:
        report = build_report(args.db, short_words=args.short_words, max_ids=args.max_ids)
    except UnreadableDatabase as error:
        print(f"Chunk QA could not check the database: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(f"Chunk QA could not load contracts/chunk.schema.json: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 1 if report["error_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
