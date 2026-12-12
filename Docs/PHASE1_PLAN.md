# Phase 1 scaffold plan

Build a local, credential-free starting point that each lane can use independently. The first gate is reviewed v1 contracts with a runnable mock. Use the starter kit as the baseline if the legacy source is still unavailable. The [audit](AUDIT.md) records the reuse decisions awaiting source evidence. The [roadmap](ROADMAP.md) assigns product implementation and live gates after the scaffold.

## Target tree

```text
.
├── .env.example                       # Root template with names and blank values
├── .gitignore
├── .github/
│   ├── CODEOWNERS
│   └── workflows/check.yml
├── Makefile
├── pyproject.toml                      # Python 3.11+ with reviewed dependency pins
├── package.json                        # TypeScript workspace, with lockfile
├── contracts/                         # Core-owned interfaces and examples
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
│   ├── AGENTS.md                       # Existing shared backend rules
│   ├── app/
│   │   ├── main.py, config.py, mock.py
│   │   ├── api/                        # Core routing and Data-owned admin handlers
│   │   ├── domain/AGENTS.md            # Core
│   │   ├── guardrails/, verify/
│   │   ├── adapters/
│   │   │   ├── llm/, embeddings/, speech/
│   │   │   └── storage/AGENTS.md       # Data
│   │   └── ingestion/AGENTS.md         # Data owns ingestion, Eval owns facts, conflict and stale
│   └── tests/
├── fixtures/
│   ├── api/, crawl/, chunks/, facts/
│   └── README.md
├── eval/
│   ├── AGENTS.md                       # Existing Eval and facts rules
│   ├── benchmark/dev.jsonl
│   └── run.py
├── widget/AGENTS.md                    # Existing Interface rules
├── admin/AGENTS.md                     # Interface
├── demo/AGENTS.md                      # Interface
├── infra/README.md                     # Core ownership and deployment plan
├── scripts/
│   ├── dev.ps1, mock.ps1, check.ps1, eval.ps1
│   └── check_contracts.py, check_ignores.py
└── Docs/
    ├── STATUS.md
    ├── DATA_MODEL.md
    └── BENCHMARK.md
```

The starter kit already supplies the root, backend, eval and widget `AGENTS.md` files. The plan extends local instructions at the nearest paths. Backend guidance names Core ownership for `domain/`, `guardrails/`, `verify/`, provider adapters and app composition. The ingestion guidance names the Data owner and the Eval ownership of `facts.py`, `conflict.py`, and `stale.py`. Interface guidance covers the sibling `admin/` and `demo/` paths explicitly. Contracts and infra stay with Core. Data owns storage and crawl fixtures, Eval owns fact and benchmark fixtures, and Interface owns presentation fixtures. Shared config changes go through lane review with one section per lane in `Docs/STATUS.md`.

## Contracts to freeze

Harshal opens the initial contract PR with all lanes reviewing. Record ownership, v1 compatibility rules, examples, and how to bundle the OpenAPI document for clients. Announce later changes and label the PR `contract-change` before dependent lanes adopt them. CI validates examples against canonical schemas and checks local references. Generate or import type representations from the canonical enum so handwritten copies cannot drift.

| File | Proposed contents | Consumers |
| --- | --- | --- |
| `path.schema.json` | `ANSWER`, `GUIDE`, `CLARIFY`, `HAND_OFF`, `CANNOT_FIND`. | All four lanes |
| `answer.schema.json` | Terminal object with `path`, `language`, `claims[{text, source_ids[]}]`, `followups[]`, optional `handoff_channel`, `confidence`, and resolved source records for display. Fact claims need cited source IDs. Source records contain canonical URL, title and anchor. A refusal can have empty claims and a verified closest-page/care guide when available. `CLARIFY` presents all matching criteria without ranking. | Core, Eval, Interface |
| `chat-stream.schema.json` | Named SSE `status`, `reveal`, and `error` payloads. Status holds progress codes. The terminal reveal holds the verified answer. Errors carry a stable code and request ID. Define the event order, termination on error, and display behavior on disconnect. | Core, Eval, Interface |
| `openapi.yaml` | Versioned chat, health, speech and admin routes. Request/response and error schemas, admin authentication, CORS expectations, request limits, retry behavior, and JSON/SSE media types. | All four lanes |
| `chunk.schema.json` | Deterministic `sha1(canonical_url)#n` IDs, passage text, and URL, title, section anchor, product, page type, tier, language, content hash, effective date and crawl time. Specify nullability, dates and sanitization rules. | Core, Data, Eval |
| `fact.schema.json` | Product, attribute, value or range, unit, effective date, provenance, and conflict/stale state with a reviewed authoritative source when selected. | Core, Data, Eval, Interface |
| `snapshot.schema.json` | Snapshot ID, source/embedding/preprocessing versions and dimensions, artifact checksum, created time, status and active pointer semantics. Document staging, atomic activation and rollback in `contracts/README.md`. | Core, Data, Eval |
| `admin.schema.json` | Crawl run lifecycle and failure fields, refresh/run ID and idempotency, indexed versions and rollback, stale/conflict views and masked audit records. Mock response examples include authorization errors. | Data, Core, Interface |
| `examples/` | Synthetic happy and failure cases, all five paths, three languages, source joins, stale/conflict facts, snapshot versions, and malformed examples used in negative tests. | All four lanes |

Use storage interface notes in `contracts/README.md` for `search` against one active snapshot, keyed chunk reads, fact lookup, run state, and atomic snapshot activation. Data owns implementation shapes inside the adapter. A fixture-backed store fulfills the same Python interface. Agree on stable fixture IDs in the same review so Core and Eval can build their checks independently.

## Mock API and client behavior

`make mock` and `./scripts/mock.ps1` start `backend.app.mock` on loopback port `8001`. FastAPI serves the same v1 shapes proposed for production. Use a documented mock-only scenario header or seeded IDs for deterministic responses. Fixtures are labelled synthetic in the UI and never serve as real AU citations. Fixtures and mock control paths stay outside the production app.

| Route | Scaffold response and test |
| --- | --- |
| `GET /healthz` | Reports fixture mode and returns 200 without cloud or Ollama. |
| `POST /v1/chat` | Accepts message, optional session ID, and locale. Sends progress as `status` followed by exactly one `reveal` or terminal `error`; use a fetch streaming client for the POST. Covers all five paths, invalid payload, an interrupted stream, and empty sources on refusal. |
| `POST /v1/speech/transcriptions` | Deterministic synthetic masked transcript fixture and typed errors for unsupported or oversized inputs. The scaffold exercises the client with fixture audio or a scenario control. Live microphone and provider handling depend on the approved design for spoken credentials. |
| `GET /v1/admin/crawl/runs` and `GET /v1/admin/crawl/runs/{run_id}` | Serve seeded runs with status, timestamps, last success and failures. Cover missing run and authorization errors. |
| `POST /v1/admin/crawl/refresh` | Returns a fixture run with 202 and a stable idempotency response for repeat submissions. Check that the mock never performs a crawl. |
| `GET /v1/admin/conflicts` and `GET /v1/admin/stale` | Return seeded cases with provenance and reviewed authority when present. |
| `GET /v1/admin/index/versions` and `POST /v1/admin/index/rollback` | List seeded versions and simulate rollbacks with accepted, unavailable-version and unauthorized responses. |
| `GET /v1/admin/audit` | Returns seeded masked entries. Use dummy mock authorization with 401/403 branches. Production admin auth is a separately reviewed dependency. |

Check exact event names, response codes and schemas with HTTP smoke tests. Status and error events never hold answer text. UI text uses safe rendering, and links come from verified sources in the final app. Mock state is local and resets on restart. A duplicate refresh must not create duplicate work in either the mock or the later integration.

Live voice has a separate design decision. Raw speech can contain credentials before a transcript exists. The owner should decide whether offline on-device transcription can be part of the trusted input guard, where masking occurs before the transcript leaves that boundary, and confirm how that interpretation fits the current masking rule. Keep the cloud speech path synthetic until the team approves a handling design. If the rule cannot be met, record live voice as an unmet requirement.

## Commands, local mode and CI

Use Git, Python 3.11+, and a supported Node LTS. Create a virtual environment at `.venv/`, install the pinned scaffold dependencies, and run `npm ci` once the workspace lockfile lands. Local configuration comes from shell settings, with a name-only `.env.example` for documentation. Keep copied `.env` files out of the workspace and never auto-load them. A clean checkout runs these entry points without AWS credentials.

| Make target | PowerShell counterpart | Behavior |
| --- | --- | --- |
| `make dev` | `./scripts/dev.ps1` | Select `AUTTAR_MODE=local` by default and launch the FastAPI app on loopback `8000`. Scaffold health reports readiness and a typed unavailable response for unimplemented capabilities. npm serves the interface separately. |
| `make mock` | `./scripts/mock.ps1` | Launch the loopback fixture API with no provider clients, crawler, or persistence. |
| `make check` | `./scripts/check.ps1` | Run the same schema, mock smoke, ignore, backend and available interface checks. Print failures and return a nonzero exit code on any failed check. Resolve paths from the repo root and use the selected virtual environment. |
| `make eval` | `./scripts/eval.ps1` | Run dev cases against a selected local/mock API. Emit a small local report and label mock results as fixture checks. Add `make eval-test` for the sealed tagged run later. |

Select one local stack in the Core/Data review. The proposed baseline is Ollama with a configurable answer/router model and `bge-m3` embeddings, SQLite for state, and FAISS plus BM25 for retrieval. Validate native installability on Windows before pinning FAISS. Use Chroma if the team needs a portable supported adapter, with the same contract. Persist disposable state under ignored `data/`. Document the Ollama startup and model pulls only after exact model IDs and laptop requirements are checked. Start real local mode without cloud credentials, report missing local models clearly, and use injected fakes for deterministic checks. Keep AWS imports/clients on the AWS path, with local tests that fail on cloud initialization or external provider network calls. Production refuses to start with fixture-mode wiring.

`.github/workflows/check.yml` runs on PRs and `main` with minimal permissions. Use pinned actions and dependencies, `make check` on Linux, and `scripts/check.ps1` on Windows. Run schema and example validation, mock HTTP tests, backend tests, lint and build checks for implemented TypeScript packages, and a redacted gitleaks scan. Use gitleaks with redacted output on staged files in the local pre-commit hook. Provider and integration checks use fakes. Add an offline security fixture group covering raw PII flow and unverified reveal as those tests land. Require the check in branch protection once it exists. Live crawl, IAM credentials, cloud invocation and the sealed benchmark stay outside ordinary PR CI.

## Review sequence

PRs are additive and reviewable against the latest `main`. Each PR has one owner, the affected CODEOWNERS as reviewers, explicit pass evidence, and an update to the matching `Docs/STATUS.md` lane. The safe Git baseline is a one-time prerequisite to open PRs. The six reviews below can be prepared from the contract examples and merged in dependency order.

| Order and owner | Scope and files | Prerequisite | Accept when |
| --- | --- | --- | --- |
| Bootstrap · Harshal | After approval, write `.gitignore` and `.env.example` and initialize clean AUttar history. Verify ignores and `.env` absence by path before staging. Scan staged files with redacted output before the baseline commit. Set up the private remote, replace CODEOWNERS placeholders, and add collaborators. | Approved workspace/source, GitHub repository and real handles. | Required paths are ignored and only the reviewed root template is allowed. Baseline contains reviewed files from a fresh history. Protect `main` and add the required CI check once PR 1 lands. |
| PR 1 · Harshal · `harshal/core-v1-contracts` | Add `contracts/`, `scripts/check_contracts.py`, basic Make and PowerShell checks, `.github/workflows/check.yml`, and initial per-lane `Docs/STATUS.md`. | Bootstrap. | Examples and local references pass on Linux and Windows. Invalid path, missing source ID, and wrong fact shapes fail validation. All lanes approve and freeze v1. |
| PR 2 · Harshal · `harshal/core-mock-api` | Add deterministic FastAPI mock, API examples or fixture pointers, HTTP smoke tests, `make mock`, `scripts/mock.ps1`, and CI coverage. | PR 1 schema shapes and dependency setup. | Loopback API serves all contract scenarios. Tests show status precedes answer reveal and no network client or crawl starts. **Gate 1 completes here.** |
| PR 3 · Siddhi · `siddhi/data-fixture-store` | Add a fixture store and small crawl/chunk inputs, ownership for storage and ingestion, and `Docs/DATA_MODEL.md` with the local data paths. | PR 1 contracts. Develop with contract examples while PR 2 lands. | Same fixture input yields identical IDs twice. Store get, search and active version tests pass and Core can consume fixture JSON without SQLite. |
| PR 4 · Harshal · `harshal/core-local-runtime` | Wire backend entry point, `AUTTAR_MODE`, provider boundaries, `make dev`, PowerShell dev script, local setup, Core lane guidance and `infra/README.md`. | PR 1 output types. Use a local fake until PR 3 store lands. | Fresh setup serves local health and honest stub responses without AWS. Misconfiguration yields a typed failure. Stubbed provider roles remain marked Stubbed or Planned until tested. |
| PR 5 · Rishabh · `rishabh/interface-mock-shell` | Add TypeScript workspace, widget/admin/demo shells, Interface guidance and a browser smoke check. | PR 1 shapes and PR 2 mock for final verification. | Widget shows progress, a cited synthetic answer and a refusal. Admin handles seeded refresh and errors. Keyboard and focus smoke checks pass. |
| PR 6 · Nisha · `nisha/eval-dev-runner` | Add `eval/run.py`, synthetic `eval/benchmark/dev.jsonl`, `Docs/BENCHMARK.md`, `make eval`, and PowerShell eval script. | PR 1 labels. Mock or an in-process fake serves initial test cases. | Runner consumes validated dev inputs, rejects malformed records, records actual versus expected results and distinguishes mock evidence from product metrics. Sealed inputs stay out of ordinary CI. |

After PRs 1 and 2, Data, Core runtime, Interface and Eval can merge in any compatible order. Rebase before opening each PR. Use the work request and PR templates. Report statuses as Built only for behavior with a passing check, Stubbed for documented fixtures or placeholders, and Planned for the live crawler, verification, cloud, and other product work until each lands.

## Decisions before implementation

- Confirm the source path or supply a sanitized source snapshot inside the authorized workspace. Exclude `.env*` content, database exports, logs, raw crawls, generated dependencies and Taxbot history. The owner can choose scaffold-first while that source is prepared.
- Approve the v1 contract review and private Git bootstrap. Provide GitHub handles and assign a sealed benchmark custodian. Confirm who may authorize admin actions and review a conflicting fact for authoritative-source selection.
- Approve the authorized hosts and sitemaps, exclusions, PDF scope, and identifying user agent for the Gate 3 crawl. Robots compliance and the 1 request/second cap apply in the approved scope.
- Approve AWS integration account, budget limits, public demo origins and a pre-release candidate tag for Gate 5. Confirm enabled model and speech capabilities before provider selection, and decide the live voice boundary before connecting microphone input.
