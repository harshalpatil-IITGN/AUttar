# Phase 0 audit

Audited `E:\Hackathons\auttar-codex-kit\kit` on 12 December 2026 (IST).

## What was available

This workspace is the AUttar Codex starter kit. The [README](../README.md) instructs the team to copy it into the project repository. There is no Git metadata, Taxbot application source, `backend/app/`, `frontend/`, or `frontend-next/` in this workspace. `Docs/STATUS.md`, `.gitignore`, `Makefile`, `scripts/check.ps1`, `contracts/`, and `fixtures/` are also absent. The root `.env` was absent on a path-existence check. No `.env` content, secret value, external checkout, or live AU page was opened.

A file-by-file Taxbot audit requires the actual source. The first inventory covers all files present in the kit before these audit outputs. The conversion table below is a provisional disposition by module or file type to apply against a source manifest. It does not claim any of those implementations are present.

## Files present in the kit

| File | Disposition | Reason |
| --- | --- | --- |
| `.gitattributes` | KEEP | Preserves text and binary handling and the stated PowerShell line endings. |
| `.codex/config.toml` | KEEP | Retain the kit's tooling config provisionally. Presence was verified by filename only. |
| `.github/CODEOWNERS` | ADAPT | Replace placeholder handles and map Core, Data, Eval and facts, and Interface paths. |
| `.github/ISSUE_TEMPLATE/work_request.md` | KEEP | Captures owner, due date, acceptance test, and contract or fixture references. |
| `.github/pull_request_template.md` | KEEP | Records verification, status changes, lane ownership, and secret checks. |
| `AGENTS.md` | KEEP | Establishes AU grounding, masking, crawl approval, and scope boundaries. |
| `CLAUDE.md` | KEEP | Points another assistant at the same project rules. |
| `INITIAL_PROMPT.md` | KEEP | Preserves the Phase 0 handoff and its migration scope. |
| `README.md` | ADAPT | Add runnable AUttar setup commands when the checks pass. |
| `Docs/COLLABORATION.md` | KEEP | Defines ownership, review, release tags, and sealed evaluation. |
| `Docs/PROJECT_CONTEXT.md` | KEEP | Defines the product scope, stack, limits, and eight gates. |
| `backend/AGENTS.md` | ADAPT | Extend the shared backend rules with path-specific Core and Data ownership. |
| `eval/AGENTS.md` | KEEP | Defines split isolation and benchmark reporting. |
| `widget/AGENTS.md` | ADAPT | Preserve widget guidance and cover the sibling `admin/` and `demo/` directories with their own scoped files. |

## Provisional Taxbot disposition

Apply one disposition and a concrete file reference to every file in the supplied source before porting it. For a file that mixes generic and tax logic, extract the generic code with tests and record what was dropped.

| Candidate module or file type | Disposition | Reason and destination |
| --- | --- | --- |
| FastAPI routes, schemas, middleware, and service wiring | ADAPT | Retain generic wiring behind AUttar `/v1` contracts and put masking before provider calls and persistence. |
| Query analysis, routing, and follow-up context | ADAPT | Move reusable control flow to `backend/app/domain/` and implement the five AUttar paths and masked session context. |
| Hybrid retrieval, candidate merge, and rerank | ADAPT | Preserve reusable retrieval behavior behind storage and embedding interfaces and add AU tier, product, and freshness filters. |
| Grounding, confidence, and refusal helpers | ADAPT | Map abstention to `CANNOT_FIND` and route supported help through official cited channels. |
| Citation and claim assembly | ADAPT | Use source IDs from retrieved AU passages and add deterministic citation and number verification before reveal. |
| Generic model registry and provider selection | ADAPT | Register router, answer, embeddings, and speech roles with config versions, rollback, and fake/local/AWS wiring. |
| Concurrency, timeout, cancellation, retry, and queue primitives | KEEP | Reuse vendor-neutral bounded primitives after tests cover concurrent requests, retry, cancellation, and partial failure. |
| Admin ingestion endpoints, job state, and scheduling skeleton | ADAPT | Retain reusable run lifecycle and add authorized sitemap inputs, daily recrawl, and typed admin results. |
| Generic document parsing and chunking helpers | ADAPT | Use AU heading and table rules, canonical IDs, PDF link handling, and fixture-tested redirects and dedupe. |
| Tax prompts, CA persona, query templates, tax term dictionaries and product rules | REMOVE | Strip the Taxbot domain policy and use AU-approved content and product vocabulary. |
| Tax-specific endpoints, UI copy, suggestions, and FAQ content | REMOVE | Exclude CA and tax journeys from public and admin surfaces. |
| Tax source manifests, indexed corpora, fixtures, and benchmark questions | REMOVE | Replace Taxbot evidence with synthetic fixtures and an AU deposits and savings benchmark. |
| Legacy Pinecone, Supabase, Gemini, or Nomic integration | QUARANTINE | Keep off the import and runtime paths until the source proves it can be isolated and tested behind a disabled flag. |
| Environment files, keys, connection strings, local databases, dumps, raw logs, and cached sessions | QUARANTINE | Exclude from import and scan with redacted output after authorization. Treat any copied credentials as compromised. |
| Generated builds, dependencies, scratch material, index snapshots, and raw downloads | QUARANTINE | Keep generated and potentially sensitive data out of Git. Rebuild from reviewed source and approved inputs. |
| Taxbot Git metadata and history | QUARANTINE | Exclude from the AUttar import and start a fresh history. |
| Legacy admin UI shell, routes, and reusable components | ADAPT | Port the selected, verified source into `admin/` and replace its data access with the AUttar API. |
| Generic tests and dev/CI tooling | ADAPT | Preserve portable assertions and tooling with dummy credentials, synthetic data, and no vendor network calls. |

## Hard-coded terms, secrets, and provider coupling

| Observed location | What is hard-coded or documented |
| --- | --- |
| `INITIAL_PROMPT.md:1,3,6` | `.env`, `Taxbot`, `CA`, `tax`, `Pinecone`, `Supabase`, `Gemini`, and `Nomic` appear as migration instructions. |
| `AGENTS.md:13–14` | `.env`, `Taxbot`, and `Taxbot/` appear in the secret and workspace boundaries. |
| `Docs/COLLABORATION.md:5,16,48–50` | Names `.env` and `.env.example`, forbids importing Taxbot history, and specifies secret handling and scanning. |
| `Docs/PROJECT_CONTEXT.md:34–37` | Documents local Ollama, AWS Bedrock and Secrets Manager, and conditional retention of Pinecone, Supabase, and Gemini adapters. |
| `.github/pull_request_template.md:11–13` | Checks that no secrets, `.env`, or customer data enter a PR. |

No executable prompt, tax-specific UI string, environment loader, credential read, provider SDK import, browser key, or vendor call was observable in the supplied application scope. Secret names and coupling details from the Taxbot application remain unknown. The same applies to any tax terms beyond those in the kit documents. Review prompts, config defaults, seed data, routes, UI assets, tests, and deploy templates once the source is available. Report paths, line numbers, safe string literals, and environment variable names only. Check whether import or startup initializes legacy clients, and trace each call through its environment variable lookup to the adapter boundary. Use a redacted secret scan before staging anything. A name-only `.env.example` can be reviewed separately.

| Provider | Coupling to look for in source | Porting decision to test |
| --- | --- | --- |
| Pinecone | SDK imports, index and namespace lifecycle, dimensions, vector/keyword merge, filters, publish and delete semantics. | Replace vendor shapes with the retrieval and snapshot interfaces. Adapt only an isolated optional adapter. |
| Supabase | DB, storage, auth, RLS, RPC, migrations, service-role settings, and browser clients. | Use SQLite locally and DynamoDB/S3 on AWS. Keep admin authorization server-side and portable. |
| Gemini | Startup API keys, model IDs, structured-output parsing, safety handling, generation and embedding settings. | Use the model registry's typed interfaces. Verify JSON and failure paths against a fake model, then the active provider. |
| Nomic | SDK or Ollama model, model ID, vector dimension, query/document prefixes, cache keys, and existing snapshot format. | Select a project-approved multilingual embedder and rebuild snapshots if model identity, version, dimension, or preprocessing changes. |

## Admin console decision

| Criterion | `frontend/` | `frontend-next/` | Evidence needed |
| --- | --- | --- | --- |
| Stack, entry points, dependencies, and build | Directory absent | Directory absent | Read manifests, lockfiles, build config, and route inventory. Run a clean build with dummy settings. |
| Admin screens and API boundary | Unverified | Unverified | Trace ingestion runs, refresh, failures, and auth. Confirm the AU mock can drive the shell without legacy services. |
| Replacement effort and runtime cost | Unverified | Unverified | Count legacy routes and direct vendor imports. Check whether an extra hosted server is required. |
| Accessibility and mobile layout | Unverified | Unverified | Check keyboard navigation, error and loading states, focus, responsive views, and bundle size. |

For `admin/`, evaluate `frontend-next/` first and port it if it builds with dummy settings, has reusable admin routes, and can use the mock through a single replaceable API client. Select `frontend/` if it meets those criteria with less work or lower runtime cost. Start Phase 1 with the mock-backed `admin/` shell so source delivery does not block Rishabh. The evaluation order is provisional because both directories are absent.

## `.gitignore` check

`.gitignore` is absent. Each requested pattern is missing at the repository level. Add and test these rules before the first staging operation in Phase 1.

| Required coverage | Proposed rule | Check example |
| --- | --- | --- |
| `.env*` | `.env*`, then `!/.env.example` for the reviewed root template | Ignore `.env`, `.env.local`, `admin/.env.production`. Allow `/.env.example`. |
| `venv/` | `venv/` and `.venv/` | Ignore `venv/pyvenv.cfg` and `.venv/pyvenv.cfg`. |
| `node_modules/` | `node_modules/` | Ignore `widget/node_modules/example/index.js`. |
| `scratch/` | `scratch/` | Ignore `scratch/notes.txt`. |
| `diff.txt` | `diff.txt` | Ignore `backend/diff.txt`. |
| `data/` | `data/` | Ignore `data/raw/index.json`; keep small synthetic evidence under `fixtures/`. |
| `*.pdf` | `*.pdf` | Ignore `downloads/source.pdf`; generate synthetic PDF inputs in test temp space. |
| `dist/` | `dist/` | Ignore `widget/dist/widget.js`. |
| `build/` | `build/` | Ignore `admin/build/index.html`. |

Use `git check-ignore --no-index` on these hypothetical paths after Git initialization. Verify a small fixture remains eligible, confirm `.env` is absent by path check, and scan the staged set with redacted output before the first commit. Ignore rules do not remove any paths already staged or tracked.
