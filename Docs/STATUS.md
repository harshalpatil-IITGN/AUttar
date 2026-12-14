# AUttar status

## Core · Harshal

- **Built** — repository ignore checks, in-place Taxbot quarantine and a blank configuration template.
- **Built** — v1 JSON Schemas and OpenAPI, loopback SSE/admin mock, and contract suite. On native Windows, `make check` and the standalone contract suite passed all 34 cases. Both mock launchers passed real loopback HTTP checks. Gate 1 is ready for review.
- **Built** — Gate 2 Core ranks synthetic chunks with BM25 and dense cosine similarity, rejects incompatible embedding fingerprints, and selects a candidate path from the retrieved evidence. The fixture smoke prints ranked IDs and the snapshot ID for English, Hindi and Hinglish cases. Run `python -B -m backend.app.domain.fixture_retrieval`.
- **Built** — Windows checks run without the optional pytest cache. The PowerShell mock accepts `-Port`, and Make accepts `MOCK_PORT`. The full suite passed 42 tests and a mock on port 8002 returned health while the original mock served port 8001.
- **Built** — Gate 3 local citation smoke. The loopback chat endpoint searches a versioned snapshot of one reviewed AU URL and verifies each excerpt against its cited chunk before reveal. The Aarambh savings snapshot has 80 chunks. A debit-card query returned a source ID and URL, and the unsupported-topic query returned CANNOT_FIND. Manual source review is pending. The cited chunk has no section anchor.
- **Stubbed** — Gate 3 uses BM25 with local word-hash vectors and exact excerpts for English prompts in the form What does AU say about TOPIC? Ollama, bge-m3 and production language routing are pending.
- **Built** — Gate 4 Core masks sensitive digits and email before retrieval, refuses sensitive questions and sanitizes malformed requests and processing failures. The deterministic number lock validates INR amounts, percentages, dates and ranges against authoritative literals in the cited chunk for the exact product and attribute. Synthetic fixtures exercise both rejection and normalization. The local endpoint still refuses numeric excerpts pending the reviewed fact feed.
- **Planned** — Wire reviewed numeric facts into the answer path. Production provider, audit/cache, admin auth, and deployment validation remain pending.
- **Planned** — production verifier, provider interfaces and local runtime. Local baseline is a Windows laptop with 16 GB RAM and no GPU. Target Ollama `llama3.1:8b` with a 3–4B fallback, `bge-m3` behind the embeddings interface and a fake LLM for tests.

## Data · Siddhi

- **Built** — Phase 2A sitemap inventory, scoped crawl, local snapshot ingestion and SQLite reporting. Synthetic tests cover host redirects, robots, retry and site-block behavior, conditional recrawls, canonical chunk replacement and tombstones, HTML accordions, PDF tables, and deduplication.
- **Stubbed** — Product and language labels use URL path and text heuristics. Pages with unusually short HTML text are reported for review.
- **Built** — The first live run completed with 150 URL outcomes and 3,328 chunks in SQLite. The Core citation smoke reads that database without fetching more pages.
- **Planned** — Browser rendering, a semantic vector index, and a wider live citation review.

## Eval and facts · Nisha

- **Planned** — dev benchmark and conflict review. Nisha holds the sealed test half.
- Provisional targets are citation accuracy ≥95%, unsupported claims ≤2%, and p50 verified-answer latency <3 s using a cloud model. Local mode has no latency target.

## Interface · Rishabh

- **Planned** — mock-backed widget and admin console. Admin requires an explicit role check. Voice and AWS deployment are outside Phase 1.
