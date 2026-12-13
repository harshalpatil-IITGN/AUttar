# AUttar status

## Core · Harshal

- **Built** — repository ignore checks, in-place Taxbot quarantine and a blank configuration template.
- **Built** — v1 JSON Schemas and OpenAPI, loopback SSE/admin mock, and contract suite. On native Windows, `make check` and the standalone contract suite passed all 34 cases. Both mock launchers passed real loopback HTTP checks. Gate 1 is ready for review.
- **Planned** — production verifier, provider interfaces and local runtime. Local baseline is a Windows laptop with 16 GB RAM and no GPU. Target Ollama `llama3.1:8b` with a 3–4B fallback, `bge-m3` behind the embeddings interface and a fake LLM for tests.

## Data · Siddhi

- **Planned** — snapshot compatibility, prefix-based tombstones, crawler and storage. No crawl scope has been approved. Planned user agent is `AUttarBot/0.1 (hackathon prototype; contact: <team email>)`.

## Eval and facts · Nisha

- **Planned** — dev benchmark and conflict review. Nisha holds the sealed test half.
- Provisional targets are citation accuracy ≥95%, unsupported claims ≤2%, and p50 verified-answer latency <3 s using a cloud model. Local mode has no latency target.

## Interface · Rishabh

- **Planned** — mock-backed widget and admin console. Admin requires an explicit role check. Voice and AWS deployment are outside Phase 1.
