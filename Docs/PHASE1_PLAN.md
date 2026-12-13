# Phase 1 scaffold plan

The first deliverable is a reviewed v1 contract with a credential-free mock API. The fresh AUtter history and `origin/main` already exist. The working copy contains untracked Taxbot source, artifacts and a copied `.env`. Start from the dispositions in [AUDIT.md](AUDIT.md) and the dated lane handoffs in [ROADMAP.md](ROADMAP.md). All paths and commands below describe future PRs.

## Target tree

```text
.
├── .env.example                       # Variable names and blank values
├── .gitignore
├── .github/
│   ├── CODEOWNERS
│   └── workflows/check.yml
├── Makefile
├── pyproject.toml
├── requirements/                      # Reviewed Python dependency locks
├── package.json
├── package-lock.json
├── contracts/
│   ├── AGENTS.md
│   ├── README.md
│   ├── openapi.yaml
│   ├── path.schema.json
│   ├── answer.schema.json
│   ├── chat-stream.schema.json
│   ├── chunk.schema.json
│   ├── fact.schema.json
│   ├── snapshot.schema.json
│   ├── admin.schema.json
│   └── examples/
├── backend/
│   ├── AGENTS.md
│   ├── app/
│   │   ├── main.py, config.py, mock.py
│   │   ├── api/                       # Core plumbing, Data admin handlers
│   │   ├── domain/AGENTS.md            # Core
│   │   ├── guardrails/, verify/
│   │   ├── adapters/
│   │   │   ├── llm/, embeddings/, speech/
│   │   │   └── storage/AGENTS.md       # Data
│   │   └── ingestion/AGENTS.md         # Data lifecycle, Eval facts/conflict/stale
│   └── tests/
├── fixtures/
│   ├── README.md
│   └── api/, crawl/, chunks/, facts/
├── eval/
│   ├── AGENTS.md
│   ├── benchmark/dev.jsonl
│   └── run.py
├── widget/                            # AGENTS.md, manifest, src/ and tests/
├── admin/                             # AGENTS.md, manifest, src/ and tests/
├── demo/                              # AGENTS.md and local client walkthrough
├── infra/AGENTS.md
├── infra/README.md
├── scripts/
│   ├── dev.ps1, mock.ps1, check.ps1, eval.ps1
│   └── check_contracts.py, check_ignores.py
└── Docs/
    ├── STATUS.md
    ├── DATA_MODEL.md
    └── BENCHMARK.md
```

Keep the existing root, backend, eval and widget guidance as the starting point. The new Core files, including `contracts/AGENTS.md` and `infra/AGENTS.md`, specify ownership, verified reveal and contract-change review. Data's storage and ingestion instructions name the local-only fixture path and split its ingestion work from Nisha's `facts.py`, `conflict.py` and `stale.py`. Eval keeps dataset split and scoring rules at `eval/AGENTS.md`. Interface adds `admin/AGENTS.md` and `demo/AGENTS.md` for the siblings and retains mock-first, keyboard and Shadow DOM rules in `widget/AGENTS.md`. Data owns crawl/chunk fixtures, Eval owns facts and benchmark cases, Interface owns presentation cases, and Core owns canonical schema examples at `contracts/examples/`. Shared manifests, scripts and `Docs/STATUS.md` follow lane review.

## Contracts to freeze

Harshal owns the contract PR. All four lanes review names, types, nullability, error codes, paging, version pins and examples. `contracts/README.md` documents format versions, source of truth, local refs, bundling and semantic validation. Changes after freeze go through Core with a labelled `contract-change` PR and advance notice. Generate or import client/server types from the canonical schemas.

| File | Shape or decision | Consumers |
| --- | --- | --- |
| `openapi.yaml` | v1 chat, speech, health and admin operations. Define auth, idempotency and cursor parameters, request size limits, bounded timeouts, error envelope and JSON/SSE media types. | All lanes |
| `path.schema.json` | `ANSWER`, `GUIDE`, `CLARIFY`, `HAND_OFF`, `CANNOT_FIND`. Reused by the answer schema, API and eval labels. | All lanes |
| `answer.schema.json` | Role result carries `path`, `language`, `claims[{text,source_ids[]}]`, follow-ups, optional official channel and confidence. Define structured criteria/options for `CLARIFY`. A separately typed terminal reveal resolves verified source records with URL, title, anchor and snapshot. `CANNOT_FIND` can have empty claims and optional verified help. | Core, Eval, Interface |
| `chat-stream.schema.json` | SSE `status` has only progress and request metadata. `reveal` carries the verified terminal payload. `error` has a stable code and request ID. Define ordering, completion and interrupted stream behavior. | Core, Eval, Interface |
| `chunk.schema.json` | `sha1(canonical_url)#n` chunk ID, text/section/table fields, canonical URL, title, anchor, product, page type, tier, language, hashes, effective date and crawl time. IDs resolve within a pinned snapshot. | Core, Data, Eval |
| `fact.schema.json` | Product and attribute, exact value/range and unit, effective time and chunk provenance. Provide conflict and stale state, with an auditable authority decision when approved. | All lanes |
| `snapshot.schema.json` | Snapshot ID, source set/hash, embedding provider/model/revision, dimensions, distance metric, preprocessing and sparse fingerprint, artifact checksums and lifecycle. | Core, Data, Eval |
| `admin.schema.json` | Run states, failure codes, last success, refresh/rollback contracts, version list, stale/conflicting facts and masked audit entries. Define separate read/write permissions. | Core, Data, Interface |
| `examples/` | Synthetic positive and negative examples. Cover all paths, three languages, typed errors, stream interruption, wrong product, conflict/stale, mismatched snapshot and repeated refresh. | All lanes |

Document the storage seam in `contracts/README.md`. Core can call `search` against one pinned snapshot, resolve chunks by ID and look up approved facts. Data publishes validated manifests and atomically advances the active version. Duplicate jobs reuse a stable run ID, partial writes remain inactive, and retry or rollback uses immutable artifacts. A fake store and the local SQLite/vector adapter implement the same storage entry points. The validator checks schema shapes and cross-record invariants such as resolving every claim reference in the same snapshot. Negative controls include unknown source IDs and incompatible embedding models with matching dimensions.

The chat API runs size checks and masking before provider or state access. Optional guide and handoff links resolve to cited official sources. Production number verification and routing are roadmap work. The scaffold records their fixture-only status.

## Mock API

`make mock` and `./scripts/mock.ps1` start `backend.app.mock:app` on `127.0.0.1:8001`. Seed sample IDs and a mock-only scenario header. The mock uses synthetic payloads without provider initialization, crawling or persistent storage. Use the same v1 HTTP and SSE schema as the future runtime. Static UI dev builds accept an explicit loopback mock origin. Fixtures and mock controls stay outside the public build.

| Endpoint | Scaffold behavior and smoke check |
| --- | --- |
| `GET /healthz` | Returns 200 and a visible fixture-mode marker without Ollama or cloud dependencies. |
| `POST /v1/chat` | Accepts message, optional session ID and locale. On a connected stream, returns SSE status and exactly one verified synthetic `reveal` or terminal `error`. Covers all paths, three locales, invalid request and interrupted stream. POST clients use fetch streaming with incremental decode and cancellation. |
| `POST /v1/speech/transcriptions` | Accepts a strict synthetic audio fixture and returns a masked transcript fixture. Covers denied access, unsupported media and size errors. No storage of raw submissions. |
| `GET /v1/admin/crawl/runs`, `GET /v1/admin/crawl/runs/{run_id}` | Seeded crawl runs, last success and failures. Check pagination, unknown run and permission errors. |
| `POST /v1/admin/crawl/refresh` | Returns 202 with run ID. Retries with the same idempotency key return that ID. A changed request under that key returns 409. The mock schedules no real work. |
| `GET /v1/admin/conflicts`, `GET /v1/admin/stale` | Seeded review states and cited provenance. Include selected authority and unresolved cases. |
| `GET /v1/admin/index/versions`, `POST /v1/admin/index/rollback` | Seeded active/prior versions and deterministic accepted, missing, incompatible or unauthorized outcomes. |
| `GET /v1/admin/audit` | Seeded masked records. Dummy role checks exercise 401 and 403 plus permitted reads. |

Tests assert content types, event order, schema validation, stable retries, and no answer reveal on an interrupted/invalid stream. The widget displays an explicit fixture label. Links in samples resolve only to synthetic example origins. Production role authorization is a separate reviewed implementation under Gate 4. Approve the live speech input boundary before enabling the microphone or external transcription. A trusted device-local transcription and masking step may fit the privacy rule if the team approves and tests it. Raw audio may contain credentials before a transcript exists.

## Local setup and CI

Use a fresh Python 3.11+ virtual environment and a reviewed Node LTS. Verify native Windows and Linux dependency installation using a reference Python version before claiming support for newer versions. Proposed local stack is Ollama for router/answer, `bge-m3` for multilingual embeddings, SQLite for expiring state and FAISS plus BM25 for search. Confirm model IDs/revisions, memory and package installability in the Core/Data review. If FAISS cannot be installed reliably on the team's Windows setup, qualify Chroma behind the same store seam. Retain only one default after qualification. Test doubles cover both Windows/Linux checks and developer setup when a local model is unavailable.

Proposed Windows setup after the applicable PRs merge. The root README records exact pinned tool versions and local model pull commands when selection is complete.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
npm ci
.\scripts\check.ps1
.\scripts\mock.ps1
```

Use a static Vite build for the proposed React/TypeScript admin shell. Use a second terminal for `npm run dev --workspace @auttar/admin` when the Interface PR lands. The mock smoke path works with Git, Python and the reviewed packages, with no model download. To try the real local app, start Ollama on loopback, install the approved models, build the small fixture snapshot, set `AUTTAR_MODE=local` and run `.\scripts\dev.ps1`. Put disposable snapshots, SQLite and eval outputs under ignored `data/`. Shell settings feed documented variables. The app never auto-loads copied dotenv files. Expose typed unavailable errors for missing models and unimplemented roles. Local tests fail if a cloud or legacy client initializes. AWS mode only starts with its explicit reviewed storage and provider wiring. Fixture mode has a separate loopback entry point.

| Make target | PowerShell counterpart | Proposed behavior |
| --- | --- | --- |
| `make mock` | `.\scripts\mock.ps1` | Serve the loopback fixture API on port 8001. |
| `make dev` | `.\scripts\dev.ps1` | Serve the local app on loopback port 8000 with local config and truthful readiness. |
| `make check` | `.\scripts\check.ps1` | Run a single shared check list for ignores, contracts, offline backend, HTTP and available frontend lint/build/smoke. Return nonzero on any failure and use the repo root plus selected venv explicitly. |
| `make eval` | `.\scripts\eval.ps1` | Run dev cases against a selected local or mock endpoint and write only local outputs. Label fixture results accordingly. Gate 8 adds the custodian-controlled `make eval-test` for a release tag. |

The CI workflow `.github/workflows/check.yml` runs on PRs and `main`. Give its token repository read access. Pin action revisions and dependencies. Use Linux `make check` and Windows `scripts/check.ps1` with native paths. Validate schemas, references and examples, then test mock HTTP semantics and offline backend behavior. Interface PR adds `npm ci`, lint, TypeScript and production bundle checks plus a browser smoke against the mock. Add a secret scanning check with redacted output and an optional equivalent staged pre-commit command documented for local use. Require the resulting CI check through branch protection after it is available. Live crawl, cloud keys, live provider calls and sealed benchmark inputs stay outside ordinary PR CI.

## Ordered PRs

Use the existing AUtter baseline. Before staging, get the owner's approval to move the copied `.env` out of this checkout and address confirmed legacy credentials as recorded in the audit. Verify its absence by path. Select and scan explicit reviewed files with redacted output. For every PR use the owned lane branch, a code-owner review, and pass evidence. Keep shared edits small and rebase before publishing. The first PR creates `Docs/STATUS.md` sections for all four lanes. Later PRs update only the sections they own and mark features Built, Stubbed or Planned with evidence.

| Order and owner | Scope and files | Depends on | Accept when |
| --- | --- | --- | --- |
| **PR 1 · Harshal · `harshal/core-repo-baseline`** | Correct `.gitignore`, add blank `.env.example`, propose real `.github/CODEOWNERS` entries, add ignore check and initial `Docs/STATUS.md`. Review private repo access/protection with owner. | Authorization for hygiene and rotation, real collaborator handles. | All requested root/nested ignore cases pass, blank template and expected Markdown/fixture paths are eligible, copied env is absent, redacted scan clean and only reviewed files are staged. |
| **PR 2 · Harshal · `harshal/core-v1-contracts`** | Add `contracts/`, validators, minimal `pyproject.toml`/lock, `Makefile` and `scripts/check.ps1`, base `.github/workflows/check.yml` and Core guidance. | PR 1 for merge. All four lanes can review draft schemas during PR 1. | Valid examples and references pass Linux/Windows checks. Invalid path, unresolved source, wrong fact and mixed snapshot tests fail with typed evidence. Owners approve freeze. |
| **PR 3 · Harshal · `harshal/core-mock-api`** | Add `backend/app/mock.py`, synthetic API scenarios, HTTP tests, Make/PowerShell mock entries. | PR 2. | Scenario smoke covers all paths, status/reveal ordering, idempotency and auth branches. No network service beyond loopback. **Gate 1 completes here.** |
| **PR 4 · Siddhi · `siddhi/data-fixture-store`** | Add `fixtures/{crawl,chunks}/`, store interface implementation and fake, Data `AGENTS.md` files and `Docs/DATA_MODEL.md`. | PR 2 shapes. Use examples while PR 3 lands. | Fixture ingestion yields stable IDs twice. Store search/read, fingerprint guard and inactive failed publish tests pass. Core/Eval can use seed JSON and fake storage before native DB work. |
| **PR 5 · Harshal · `harshal/core-local-runtime`** | Add isolated app and typed `AUTTAR_MODE` config, registry roles, `make dev`/PowerShell, Core lane guidance and `infra/README.md`. | PR 2 and reviewed local dependency choices. Inject a fake store while PR 4 lands. | Clean setup serves local health and explicit capability status without AWS or copied env. Fake adapters prove masking occurs before any role call. Real local smoke verifies fixture search/role wiring once pins and models are approved. |
| **PR 6 · Rishabh · `rishabh/interface-mock-shell`** | Add TypeScript workspace/lock, widget/admin/demo shells and instructions, extracted Next admin patterns, typed client, keyboard and CI build/smoke checks. | PR 2 examples for coding, PR 3 for HTTP acceptance. | Build and browser smoke run without legacy or cloud credentials and show progress, synthetic citations, refusal, seeded admin states and accessible keyboard/focus. Production build excludes mock credentials. |
| **PR 7 · Nisha · `nisha/eval-dev-runner`** | Add `eval/run.py`, dev JSONL, `fixtures/facts/`, scoring notes, `Docs/BENCHMARK.md` and eval command parity. | PR 2 types. Use a fake response or PR 3 for end-to-end acceptance and PR 4 IDs for ingestion fixtures. | Runner validates case schema, rejects missing labels, records expected/actual results and labels mock numbers as fixture checks. Sealed inputs remain restricted. |

After PR 2, frame PRs 3–7 around the examples and independent fakes. Merge each after its acceptance check and required predecessor. Feature PRs then port reusable legacy logic as described in the audit. Candidate and release deploys, real crawl/index publishes and the sealed benchmark are later gates.

## Questions and approvals

- **Git and credentials.** Confirm real GitHub handles for Siddhi, Nisha and Rishabh, collaborator roles and who can change branch protection. Approve the reviewed baseline file set, relocation of the copied env and the rotation plan for confirmed keys. Confirm who owns rotation with the original issuers.
- **Product contract and stack.** Approve Phase 1 PRs 1–7, v1 contract review and the React admin extraction from `frontend-next`. Which laptops and model sizes should the local stack support? Confirm the vector engine after Windows/Linux checks. Who owns the sealed split and what measurable quality and latency thresholds govern freeze?
- **Crawl and authoritative sources.** Which AU hosts, sitemap URLs, exclusions, PDFs and identifying user agent are authorized? Who can review conflicting fees/rates, choose the authoritative source and approve the official help links? Gate 3 needs explicit live crawl or approved evidence authorization.
- **Admin and voice.** Who can read audit logs, trigger refresh or rollback and review facts? Which admin identity provider and trusted speech-to-masked-text boundary should the prototype use? Approve permissions and audio handling before connecting real data.
- **AWS and release.** Confirm the approved account, region, enabled providers, per-lane spend limits and demo origins. Approve secrets/IAM and the public candidate deployment separately before the live gate. Confirm who signs the release tag and submission.
