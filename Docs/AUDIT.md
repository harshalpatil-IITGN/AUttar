# Phase 0 audit

Audit of `E:\Hackathons\AU-Saarthi` on 13 December 2026 (IST). The worktree has the AUtter starter on `origin/main` and an untracked Taxbot application copy. Source, configuration and dependency manifests were reviewed statically. The review covered ignored path names and artifact metadata as well as Git-visible files. The copied `.env` was identified by path only. Its contents, the database, generated builds, installed dependencies, corpus documents and runtime log were outside the content review. No application, frontend build, credentialed operation or crawl ran.

## File inventory and disposition

**KEEP** ports a generic asset with its current role. **ADAPT** extracts reusable parts behind AUttar contracts. **REMOVE** drops a legacy-only file from the product. **QUARANTINE** excludes local or sensitive material from staging, fixtures and runtime. These are migration decisions for review.

### Backend and workspace

| File | Disposition | Reason |
| --- | --- | --- |
| `.gitignore` | ADAPT | Preserve working secret/cache rules, close the gaps below, and allow versioned project docs. |
| `backend/main.py` | ADAPT | Extract service composition, hybrid retrieval, abstention intent and the admin run lifecycle into separate modules. |
| `backend/ingestion.py` | ADAPT | Reuse PDF extraction and bounded batch processing behind storage and embedding interfaces, with AU-specific headings and intact tables. |
| `backend/database.py` | ADAPT | Extract SQLite connection and transaction patterns for runs, masked state and TTLs under `adapters/storage/`. |
| `backend/requirements.txt` | ADAPT | Pin a minimal FastAPI and local stack, with legacy SDKs outside default installs. |
| `backend/backfill_documents.py` | REMOVE | One-off catalog backfill names three tax-law PDFs and updates the legacy Supabase registry. |
| `backend/supabase_table_init.sql` | REMOVE | The Taxsutra identity, session, message and quota tables are outside AUttar's storage contract. |
| `backend/bm25_gemini.json` | QUARANTINE | Corpus-trained term frequencies belong to the inherited tax index. |
| `backend/bm25_model.json` | QUARANTINE | Byte-identical to `bm25_gemini.json` and has the same corpus coupling. |
| `backend/bm25_ollama.json` | QUARANTINE | This distinct tax-corpus model is the active legacy sparse artifact and must be rebuilt for AU. |
| `backend/taxbot.db` | QUARANTINE | Ignored SQLite database could contain chat histories and user data. |
| `backend/output.txt` | QUARANTINE | Ignored local runtime output could include identifiers or operational details. |
| `diff.txt` | QUARANTINE | Unignored 833-line patch of `backend/main.py` includes legacy changes and could carry credential material. |
| `scratch/remote_main.py` | QUARANTINE | Divergent backend snapshot contains hard-coded auth defaults and an older Gemini embedding path. |
| `scratch/remote_database.py` | QUARANTINE | Divergent Supabase/SQLite snapshot shares the old database and identity model. |
| `scratch/remote_admin_page.js` | QUARANTINE | Stale Next admin snapshot relies on legacy endpoints and browser-stored admin tokens. |
| `scratch/remote_ChatArea.js` | QUARANTINE | Stale TaxBot chat UI includes CA-oriented copy and the old answer transport. |
| `scratch/test_embedding_mismatch.py` | QUARANTINE | Manual diagnostic loads legacy env settings and calls Pinecone, Gemini and Ollama with tax data. |
| `.env` (path only) | QUARANTINE | Copied configuration can contain Taxbot credentials and must stay outside the AUttar working copy before staging. |

Sensitive and generated trees have a single disposition that applies to **every file** under the listed path. The corpus counts come from filenames, with 66 files across the six input sets.

| Path | Disposition | Reason |
| --- | --- | --- |
| `backend/data/docx_data/**` (1) | QUARANTINE | Legacy definitions document is outside the approved AU corpus. |
| `backend/data/pdf_data/**` (26) | QUARANTINE | Acts, rules, circulars and Taxsutra publications are tax sources. |
| `backend/data/pptx_data/**` (12) | QUARANTINE | Legacy tax presentations are outside AU product evidence. |
| `backend/data/txt_data/**` (3) | QUARANTINE | Legacy recording transcripts could contain personal or proprietary material. |
| `backend/data/vtt_data/**` (23) | QUARANTINE | Legacy webinar and podcast captions are outside AU content scope. |
| `backend/data/xlsx_data/**` (1) | QUARANTINE | Legacy flow chart is outside the AU evidence set. |
| `backend/__pycache__/**` | REMOVE | Compiled Python artifacts are regenerated from reviewed source. |
| `venv/**` | REMOVE | Create a fresh `.venv/` from the new pins for each development machine. |
| `frontend-next/node_modules/**` | REMOVE | Installed packages are reproducible from a reviewed lockfile. |
| `frontend-next/.next/**` | REMOVE | Generated build output can bake in old config and is reproducible. |
| `auttar-codex-kit/**` | REMOVE | Duplicate AUttar planning kit has canonical files at the project root. |

The root AUttar GitHub templates, instructions, planning docs, and the existing `backend/AGENTS.md`, `eval/AGENTS.md` and `widget/AGENTS.md` belong to the AUttar baseline. The three ignored AU challenge/ideation documents under `Docs/` were observed by name only and are outside the Taxbot inventory.

### Frontends

| File | Disposition | Reason |
| --- | --- | --- |
| `frontend/app.py` | REMOVE | Streamlit chat is tightly bound to Taxbot sessions and offers only backend health and a session sidebar. |
| `frontend/requirements.txt` | REMOVE | Its Streamlit and requests dependencies have no AUttar admin runtime role. |
| `frontend-next/.gitignore` | ADAPT | Promote useful framework ignores to root coverage for all workspaces. |
| `frontend-next/AGENTS.md` | KEEP | Keep the framework-version guidance with the legacy Next app while reviewing the port. |
| `frontend-next/CLAUDE.md` | REMOVE | This is a tool-specific pointer to the legacy app's instructions. |
| `frontend-next/eslint.config.mjs` | ADAPT | Reuse JSX rules where they apply to the admin destination's toolchain. |
| `frontend-next/jsconfig.json` | ADAPT | Adjust alias and path settings for the new admin workspace. |
| `frontend-next/next.config.mjs` | REMOVE | Default configuration contributes no admin behavior to a static shell. |
| `frontend-next/package.json` | ADAPT | Preserve reviewed React dependencies and scope the scripts to the new workspace. |
| `frontend-next/package-lock.json` | ADAPT | Use existing pins as input and regenerate the workspace lock from the reviewed manifest. |
| `frontend-next/README.md` | REMOVE | Legacy setup encourages Taxbot provider settings and seed steps that AUttar excludes. |
| `frontend-next/public/file.svg` | REMOVE | Framework starter graphic adds no admin functionality. |
| `frontend-next/public/globe.svg` | REMOVE | Framework starter graphic adds no admin functionality. |
| `frontend-next/public/next.svg` | REMOVE | Framework starter logo is unnecessary in AUttar. |
| `frontend-next/public/vercel.svg` | REMOVE | Framework starter logo is unnecessary in AUttar. |
| `frontend-next/public/window.svg` | REMOVE | Framework starter graphic adds no admin functionality. |
| `frontend-next/src/app/favicon.ico` | REMOVE | Replace the inherited favicon with approved AUttar branding. |
| `frontend-next/src/app/admin/page.js` | ADAPT | Port the admin layout, tables and progress states against a single typed AU v1 client. |
| `frontend-next/src/app/globals.css` | ADAPT | Extract general theme, form and responsive admin styles and check focus, contrast and zoom. |
| `frontend-next/src/app/layout.js` | ADAPT | Replace the tax metadata and remove the zoom cap from the retained layout patterns. |
| `frontend-next/src/app/page.js` | REMOVE | This is the legacy auth-gated chat root and AUttar ships a Shadow DOM widget. |
| `frontend-next/src/app/page.module.css` | REMOVE | Chat/landing styles are outside the admin migration. |
| `frontend-next/src/components/AuthGate.js` | REMOVE | Taxsutra registration, URL tokens and dummy-mode access belong to the legacy identity flow. |
| `frontend-next/src/components/ChatArea.js` | REMOVE | Tax chat, transcript export and raw streaming are outside the new verified widget architecture. |
| `frontend-next/src/components/Sidebar.js` | REMOVE | Old chat sessions and Pinecone status display have no AUttar admin role. |

### Reuse seams inside the mixed backend modules

| Code location | Disposition | Migration boundary |
| --- | --- | --- |
| `main.py:133–200` dense/sparse query | ADAPT | Keep independent dense/sparse signals and weighted merge as a baseline. Test score normalization, AU tier/product filters, reranking and explicit degradation away from Pinecone response shapes. |
| `main.py:203–300,362–545` citations and abstention | ADAPT | Keep relevance, source attribution and refusal intent. Replace substring detection and document-level tags with structured claims, stable passage IDs, deterministic verification and a typed `CANNOT_FIND`. |
| `main.py:75–130,262–301,462–517,762–790` provider selection | ADAPT | Retain the selection seam and consolidate the current distributed switches in a registry with router, answer, embeddings and speech roles with config versions and rollback. |
| `main.py:48–49,531–543,587–636` cache and session writes | REMOVE | Global question-only cache and raw transcript persistence lack mask, session/freshness isolation and verified provenance. |
| `main.py:681–746,806–835` authentication | REMOVE | Drop Taxsutra/dummy auth and require server-side admin role and action authorization under a new identity policy. |
| `main.py:837–1125` admin ingestion | ADAPT | Preserve the refresh/progress/failure lifecycle. Move writes to idempotent sitemap jobs with an immutable snapshot and atomic activation. |
| `main.py:938–1125` and `ingestion.py:603–650` concurrency | ADAPT | Keep ordered batches, progress and terminal signaling. Replace per-request daemon threads and unbounded progress queue with bounded worker capacity, timeouts, single-writer behavior and retry-safe state. |
| `ingestion.py:85–110,429–511` extraction/chunking | ADAPT | Retain PDF/page parsing and BM25 fit/search concepts, then regenerate AU fixtures by heading/table and canonical URL. |
| `ingestion.py:111–428` office/VTT/video parsers | REMOVE | Office and transcript ingestion are outside the sitemap and linked-PDF prototype. |
| `database.py:29–95,112–236` SQLite helpers | ADAPT | Retain query/transaction patterns with AU-owned schema, masked inputs, expiry and session ownership. |

## Hard-coded Taxbot and tax vocabulary

These locations identify changes at the migration seam as well as copied strings. Line numbers refer to the audited working files.

| File and locations | Hard-coded domain signals |
| --- | --- |
| `backend/main.py:45,86–102,249–257,434–447,550–551,681–746,775–782,812–817` | `TaxBot API`, `TAXBOT_JWT_SECRET`, `taxbot-hybrid-index`, `Tax Law`, `tax documents`, `tax consultant`, `process_tax_query`, Taxsutra user labels and token integration and admin email suffix, and the follow-up prompt for a `CA` talking to a `Tax Assistant` about `Indian Income Tax law`. |
| `backend/ingestion.py:48–49,615` | `taxbot-hybrid-index` and `TaxBot Knowledge Base Document` embedding title. |
| `backend/database.py:29–50,103–108,114–311,475–530` and `backend/supabase_table_init.sql:2–59` | `taxbot.db`, seeded Taxsutra user, `taxbot_users`, `taxbot_sessions`, `taxbot_messages`, `taxbot_query_usage` and `taxsutra_id`. |
| `backend/backfill_documents.py:23–27` | Income-tax Act 1961, Income-Tax Act 2025 and the 2025 Income Tax Act guide titles and file basenames. |
| `frontend/app.py:5–8,47–49,99,115` | `Tax Law Assistant`, `Income Tax Act - Assistant`, `Chartered Accountants`, Pinecone status, the `section 44AD` example and tax-documents progress copy. |
| `frontend-next/src/app/layout.js:3–6` and `src/components/Sidebar.js:55–57,95–97` under `frontend-next/` | Tax Law Assistant metadata, Chartered Accountants description, TaxBot brand and Pinecone status. |
| `frontend-next/src/components/AuthGate.js:20–68,90–103,124–179` | Taxsutra token handling/browser key, registration URL/CTA, `Taxsutra Authentication` and TaxBot account copy. |
| `frontend-next/src/components/ChatArea.js:226–252,273–289,473` | `TaxBot Conversation Export`, `User (CA)`, `Assistant (TaxBot)`, `TaxBot_Chat_` download name, Income Tax Act, Chartered Accountants and the tax question prompt. |
| `frontend-next/src/app/admin/page.js:398–421,468–482` | `TaxBot Admin Panel`, Supabase-specific status, TaxBot Knowledge Base, Tax Acts and tax workshops/lectures in the upload guide. |
| `frontend-next/README.md:1–89,120,136,152–153` | TaxBot launch/setup, Taxsutra users/routing, the tax schema and legacy provider and model instructions. |
| `scratch/remote_main.py:41,77–108,129–172,202–205,371–384,517–530,767–774`, `scratch/remote_database.py:28–107` and `scratch/remote_ChatArea.js:202–241,353` | Duplicate TaxBot/Taxsutra identity and index strings, CA/Income Tax personas and legacy auth defaults. Quarantine the files in full. |
| `scratch/test_embedding_mismatch.py:17–19`, `diff.txt` and `backend/data/**` | Taxbot index name and Income-tax diagnostic query, a patch of the Taxbot backend, and tax corpus paths including CBDT, Taxsutra, Income Tax Act years, NPO, FATCA and filing material. |

## Secret use and provider coupling

| Key or control | Observed use | Phase 1 handling |
| --- | --- | --- |
| `GEMINI_API_KEY` | `main.py:76,109–110` and `ingestion.py:23,29–31` configure the legacy SDK at import. Used by chat, follow-ups, embedding and dormant video transcription paths. | Rotate the copied key if issued, remove ambient initialization and use injected fake/local adapters first. |
| `PINECONE_API_KEY` | `main.py:77,112–121` and `ingestion.py:24,58–80` can connect to the legacy index, with live index writes from ingest. | Rotate the copied key if issued and keep all old index access out of default runtime. |
| `SUPABASE_URL`, `SUPABASE_KEY` | `database.py:8–29` opens database and auth clients using the same configured key. Its privileges are unverified. `main.py:810–835` signs in and validates a user with Supabase. | Rotate copied Supabase credentials if issued, including any service-role keys. The URL locates the old deployment. Scope AU admin roles explicitly. |
| `TAXBOT_JWT_SECRET`, `JWT_SECRET` | `main.py:85–93,681–746` has a literal signing-secret fallback, a secondary env fallback and default-enabled dummy auth. The Taxsutra validation path reads `TAXBOT_JWT_SECRET`. | Remove the fallback and auth path. Ask the owner to rotate any reused signing key and revoke derived sessions where applicable. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Legacy `scratch/remote_main.py:100–101` reads both with literal defaults. The active frontend sends an entered admin password to the old login endpoint. | Quarantine scratch and rotate reused admin passwords. Keep provider credentials server-side. |
| `NEXT_PUBLIC_API_URL`, local browser tokens | `frontend-next/src/components/{AuthGate,ChatArea,Sidebar}.js` and `src/app/admin/page.js` use client-visible API base URLs. Auth and admin store bearer tokens in browser storage. The auth gate accepts a query token. | API base URL is public config. Remove URL tokens and old storage/session code from the port. Keep mock credentials synthetic and loopback-only. |
| Model/feature settings | `LLM_PROVIDER`, `EMBEDDING_PROVIDER`, `OLLAMA_BASE_URL`, `OLLAMA_LLM_MODEL`, `OLLAMA_EMBED_MODEL`, `SUGGESTION_QUESTIONS`, `RAG_TOP_K`, `MAX_OUTPUT_TOKENS`, `DUMMY_AUTH_ENABLED`, `QUERY_LIMIT_STATUS` and `DAILY_QUERY_LIMIT` appear in the legacy server. | These are configuration names. Document the reviewed AU replacements in `.env.example` with blank values. |

`main.py:42`, `ingestion.py:19` and `database.py:8` call `load_dotenv(dotenv_path="../.env")`. Scratch scripts also load a dotenv file. Importing a legacy app module is therefore enough to enable old credential use from the legacy launch directory. Actual key presence, validity, privileges and exposure remain unknown. Before any baseline commit, the owner should remove the copied file from the checkout, rotate confirmed legacy keys through their issuing services, and review a redacted scan of the selected staged files. Treat `diff.txt`, scratch and private corpus data as excluded inputs to that baseline.

| Coupling | Source evidence and consequence | Disposition |
| --- | --- | --- |
| Pinecone | `main.py:95–200,580–585,905–930,1071–1088` and `ingestion.py:48–81,489–511,603–650` bind the 768-dimension dot-product index, sparse indices and metadata, lookup/retry and upsert to Pinecone. Admin deletion removes the local document and catalogue row while leaving indexed vectors eligible for retrieval. Ingestion can create an AWS `us-east-1` index. | Reuse hybrid scoring and batching behind a portable store. Test that failed batches never activate and retired sources no longer resolve. An optional legacy adapter requires separate review and stays off by default. |
| Supabase | `database.py:8–29,112–534` couples sessions, feedback, admin viewers, document metadata and quota to old tables and a startup seed. `supabase_table_init.sql` defines no RLS policies. `main.py:830–835` validates a user without an explicit admin role check in that dependency. Quota uses a read-then-write counter. | Fresh SQLite/DynamoDB schema with scoped authorization, expiry and atomic usage/job transitions. Keep S3 for artifacts and optional Supabase outside the prototype path. |
| Gemini | `main.py:133–148,278–301,485–517,762–789,1031–1054` and `ingestion.py:348–395,463–486,607–619` use `google.generativeai`, `gemini-3.1-flash-lite` and `models/gemini-embedding-2`. Query/document task types and dimensionality are provider-specific. Scratch uses `models/text-embedding-004`. | Put selection in role interfaces with versioned configs and typed local/fake/AWS results. Exclude legacy video uploads and raw answer streaming. |
| Nomic via Ollama | `main.py:78–81,95–102,133–172` and `ingestion.py:25–27,67–77,463–486` default to `nomic-embed-text` through Ollama. The same legacy index/BM25 paths serve both LLM choices while the embedding setting can switch independently. There is no stored embedding-space check. | Rebuild AU dense and sparse artifacts for one reviewed multilingual model, revision and preprocessing fingerprint. Identical vector dimensions cannot prove compatibility. Pin the active snapshot for reads and reject mismatches. |

**Safety gaps on the normal path.** `main.py:587–600` stores raw text and derives a persisted title before any masking layer. `main.py:462–545` emits provider chunks before the fallback check, then stores and caches the output. `main.py:51–57` configures wildcard origins. Legacy sessions use caller-supplied IDs, and the admin viewer reads raw histories. Port neither the answers nor the chat storage shape. One masking boundary must precede any provider, telemetry, session title, cache key or persistence operation. Only the final verified payload is eligible for reveal. Authorize admin reads and writes independently, with masked audit events.

## Admin console decision

| Criterion | `frontend/` | `frontend-next/` |
| --- | --- | --- |
| Stack and deployment | Single Streamlit script with a Python UI process and unpinned requests. | React 19 / Next 16 App Router with lockfile and npm dev/build/lint scripts. The admin route is a client component. |
| Existing admin value | Sidebar health/provider metrics and chat session CRUD. No ingest-run console. | `/admin` already has tables, sorting, progress/log states, upload/delete/ingest controls and detail views. |
| Backend coupling | Hard-coded loopback legacy `/api` calls. Chat expects a single JSON reply from the backend's streamed query route. | Configurable base URL, but separate fetches inside components, legacy NDJSON and browser bearer storage. Old upload and chat-history views need replacement. |
| Port and risk | A new admin workspace would need most functionality implemented from scratch. | Extract layout, status indicators, tables and progress UI. Replace API access with typed `/v1/admin` operations, add crawl/last-success, stale/conflict, version/rollback and masked audit views. Validate keyboard, zoom, mobile and role-specific error cases. |

Base `admin/` on the `frontend-next` React admin components. The portable pieces are client-side. A small static build can share the demo's CloudFront delivery with a documented API-origin and admin auth boundary. Keep both legacy frontend directories as port references until the mock-driven admin passes an offline build and browser smoke check. This is a static assessment. Build, bundle size and accessibility are Phase 1 acceptance checks.

## `.gitignore` coverage

Verified with `git check-ignore -v --no-index` against representative paths. Rules in `frontend-next/.gitignore` scope coverage to the legacy Next subtree.

| Required coverage | Current result | Proposed Phase 1 rule |
| --- | --- | --- |
| `.env*` | `.env` and `.env.local` ignored at root. `backend/.envrc` escapes. `.env.example` is currently ignored. | `.env*` with `!/.env.example` for the reviewed root template. |
| `venv/` | Pass for root and nested `venv/`. Existing `.venv/` also covered. | Keep those rules. |
| `node_modules/` | Only `frontend-next/node_modules/` covered. Root and `frontend/node_modules/` escape. | `node_modules/` at root. |
| `scratch/` | Missing. `scratch/remote_main.py` is eligible for staging. | `scratch/`. |
| `diff.txt` | Missing at root and nested paths. | `diff.txt`. |
| `data/` | Only `backend/data/` covered. Root `data/` and `frontend/data/` escape. | `data/`. Use `fixtures/` for small synthetic inputs. |
| `*.pdf` | No blanket PDF rule. A PDF outside already ignored dirs is eligible. | `*.pdf`. Generate tiny PDF fixtures in test temp space. |
| `dist/` | Missing at root and in the proposed widget. | `dist/`. |
| `build/` | `frontend-next/build/` covered by its local rule. Root and `admin/build/` escape. | `build/`. |

`Docs/` and `Docs/*` also suppress new project docs such as `Docs/STATUS.md` and the nested copy's docs. Replace them with targeted download, raw artifact and presentation ignores while retaining versioned Markdown and release evidence. Cover `.next/` and frontend build artifacts across the project. Verify the allowed `.env.example`, `Docs/STATUS.md` and a small `fixtures/` example, and inspect `git ls-files` and the selected staged set because ignores only filter untracked paths.
