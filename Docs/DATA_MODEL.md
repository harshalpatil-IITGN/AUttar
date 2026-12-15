# AUttar data model

## Chunks in the local crawl database

Phase 2A ingestion writes passages to the `chunks` table in `data/auttar.db` (git-ignored, local only). The schema lives in `backend/app/adapters/storage/sqlite_crawl.py`.

| Column | Meaning |
| --- | --- |
| `id` | Chunk ID: `sha1(canonical_url)` in lowercase hex, then `#` and a one-based section ordinal (`backend/app/index_contract.py`, `chunk_prefix`) |
| `url` | Canonical page URL |
| `tier` | 1 official product or fee page, 2 FAQ or support, 3 everything else |
| `payload` | The full chunk as JSON, matching `contracts/chunk.schema.json` |

The payload repeats `id`, `url` and `tier`, so the row and the payload must agree.

## Chunk QA report

A read-only check of the `chunks` table. It opens SQLite with `mode=ro`, so it can't change or create the database. It reads rows in ID order and prints a small JSON report.

```powershell
.\.venv\Scripts\python.exe -B -m backend.app.ingestion.chunk_qa --db .\data\auttar.db
```

On Linux or macOS: `python -B -m backend.app.ingestion.chunk_qa --db data/auttar.db`.

Options:

- `--short-words N` sets the short-text warning threshold (default 20 words).
- `--max-ids N` lists at most N items per category (default 20). Counts always cover every row. Use `0` to list them all.

### What it checks

**Integrity errors** (exit code 1):

| Category | Meaning |
| --- | --- |
| `invalid_json` | The payload is not a JSON object |
| `schema_violation` | The payload breaks `contracts/chunk.schema.json`. The report lists the failing field names |
| `bad_chunk_id` | The payload ID is not `<prefix>#<positive ordinal>` |
| `id_prefix_mismatch` | The ID prefix is not `chunk_prefix(url)` for the payload URL |
| `row_mismatch` | The payload `id`, `url` or `tier` differs from the SQLite row |
| `duplicate_payload_id` | The same payload ID appears in more than one row. The SQLite primary key already blocks duplicate row IDs |

A broken row is counted and checking continues with the next row.

**Review warnings** (exit code stays 0):

| Category | Why a person should look |
| --- | --- |
| `missing_section_anchor` | Citations from this chunk can't jump to a section. A blank anchor can be legitimate: the text before a page's first heading, a heading with no `id` attribute, or a PDF all produce one. Check that the page really has no heading ID before treating it as an extraction bug. |
| `short_text` | The chunk has fewer than 20 words. The chunker aims for 400 to 500 words per chunk, and the crawl already flags whole pages under 70 words. A chunk under 20 words is about one sentence plus its heading path. That is usually a stub, a navigation fragment or a heading with no body, and rarely enough to support a cited answer. Check whether it should merge with its neighbour or be excluded. |

**Exit codes:** `0` means the database was checked and has no integrity errors (warnings may still be present). `1` means at least one invalid row or mismatched ID. `2` means the database could not be checked: the file is missing, it isn't SQLite, or there's no `chunks` table with `id`, `url`, `tier` and `payload` columns. Each of those prints a readable message to stderr.

**Privacy:** the report contains counts, chunk IDs, field names and issue categories only. Passage text is read to count words locally and is never printed.

### Example (synthetic data)

This comes from a synthetic database with four chunks on `au-example.invalid` pages: one clean, one with a blank anchor and one with a three-word stub on the savings page, plus one clean fixed-deposit chunk.

```json
{
  "database": "synthetic.db",
  "status": "ok",
  "total_chunks": 4,
  "by_product": {
    "fixed-deposit": 1,
    "savings": 3
  },
  "by_tier": {
    "1": 3,
    "2": 1
  },
  "error_count": 0,
  "warning_count": 2,
  "errors": {},
  "warnings": {
    "missing_section_anchor": {
      "count": 1,
      "items": [
        {
          "row_id": "b0d0b67b457de5fa600168dc1a5e50a6332b8da4#2"
        }
      ]
    },
    "short_text": {
      "count": 1,
      "items": [
        {
          "row_id": "b0d0b67b457de5fa600168dc1a5e50a6332b8da4#3"
        }
      ]
    }
  },
  "short_text_threshold_words": 20
}
```

Exit code: 0. If one chunk ID is changed to use another page's prefix, the same command reports `"status": "failed"` with an `id_prefix_mismatch` entry and exits with 1.

The tests in `backend/tests/test_chunk_qa.py` build their own temporary databases with the same columns as the ingestion store. They need neither the real crawl database nor a request to the AU site.
