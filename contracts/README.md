# AUttar v1 contracts

Review `openapi.yaml` and the referenced JSON Schemas together. Harshal owns changes and announces any change that affects other lanes. The contract is ready for Gate 1 review.

## Run the fixture API

From the repository root on Windows, create a fresh Python 3.11+ virtual environment and install the pinned dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.lock
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/check.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/mock.ps1
```

With GNU Make on Windows, use `make PYTHON=.venv/Scripts/python.exe check` or `make PYTHON=.venv/Scripts/python.exe mock`. On Linux with an active virtual environment, use `make check` and `make mock`. Both mock commands listen on `127.0.0.1:8001`. Stop the manual server with Ctrl+C.

```powershell
curl.exe -fsS http://127.0.0.1:8001/v1/health
curl.exe -fsS http://127.0.0.1:8001/v1/config
Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8001/v1/chat -Method Post -ContentType 'application/json' -Headers @{'X-AUttar-Mock-Path'='CLARIFY'} -Body '{"message":"Compare the fixture products","locale":"hi"}' | Select-Object -ExpandProperty Content
curl.exe -fsS -H "Authorization: Bearer mock-admin" http://127.0.0.1:8001/v1/admin/crawl/runs
curl.exe -sS -i -H "Authorization: Bearer mock-viewer" http://127.0.0.1:8001/v1/admin/crawl/runs
```

Pass `X-AUttar-Mock-Path` to select any of the five enum paths and use `locale` to choose `en`, `hi` or `hinglish`. All fixture responses carry `fixture: true`. Source URLs use `au-example.invalid`. The two mock bearer selectors are public fixtures. A missing or unknown identity returns 401 and a viewer returns 403. Every admin route requires the admin role. The fixture server runs in memory and resets on restart. For a browser client, use a local development proxy to reach the loopback API from the same origin.

Run just the contract suite with `.\.venv\Scripts\python.exe -B -m pytest backend/tests/test_contract.py -q`.

## Stream and storage invariants

A POST to `/v1/chat` sends UTF-8 SSE frames. The first `status` is `checking_sources`. The fixture verifier checks source joins before emitting `verified`. A successful stream continues with `answer`, `sources`, `followups` and `done`. Clients can buffer that group until `done` reports `ok`, then reveal atomically with citations. Discard a partial group on disconnect. Verification errors send `done` with `outcome: error` and no reveal group. The mock ignores the message after shape validation. The request contains the transient prompt and response schemas contain only fixture results and state codes.

- Answer source IDs resolve to unique passages in the pinned snapshot. `CLARIFY` includes neutral options with citations. `CANNOT_FIND` can report a refusal without a factual claim.
- Chunk IDs use the lowercase SHA-1 hex digest of the canonical URL, followed by `#` and a one-based section ordinal. To retire a page, delete all IDs beginning with `sha1(canonical_url)#` in the replacement snapshot. Rebuild dense and sparse artifacts before publication. A successful list or delete operation must not leave retired chunks retrievable.
- Index names include the model slug and vector dimension, for example `auttar-bge-m3-1024d` in the fixture. Pin one snapshot for the whole query. Reject model/provider/revision/dimension/preprocessing/metric mismatches even when the vector lengths match. Activate only a validated compatible artifact or roll back to a compatible prior snapshot.
- Fact values use decimal strings for exact comparison and reference a source ID. Nisha reviews conflicts. Refresh submissions reuse the same run for the same `Idempotency-Key` and body. A different body under the same key returns 409.

Gate 1 exercises these seams with fixtures. Real verification, deletion in persistent stores, provider wiring, crawl, admin identity integration, speech and deployments are later work.
