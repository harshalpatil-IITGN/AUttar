# Taxbot quarantine index

The copied material stays in place for reference. Root ignore rules keep it out of the Git index. The AUttar scaffold uses `backend/app/` for its own entry points and dependencies. Review and extract useful code into the owned AUttar lane before it becomes part of the runtime.

| Local paths | Reason |
| --- | --- |
| `backend/main.py`, `backend/ingestion.py`, `backend/database.py`, `backend/requirements.txt` | Mixed legacy modules with useful patterns and Taxbot startup/provider wiring. |
| `backend/backfill_documents.py`, `backend/supabase_table_init.sql` | Legacy tax catalogue and identity schema. |
| `backend/bm25_*.json`, `backend/data/`, `backend/*.db*`, `backend/output.txt` | Corpus, trained artifacts, optional user data and runtime output. |
| `frontend/app.py`, `frontend/requirements.txt`, `frontend-next/` | Legacy UI reference. New frontend/src, index and configuration are the AUtter full-page app. |
| `scratch/`, `diff.txt` | Legacy snapshots and patch that may contain credentials. |
| `venv/`, `frontend-next/node_modules/`, `frontend-next/.next/` | Copied environments and generated artifacts. |
| `auttar-codex-kit/` | Duplicate of the canonical AUttar starter files. |

Harshal owns legacy credential rotation. Treat the old credentials as compromised. Use the root name-only `.env.example` to document future AUttar configuration. The file inventory and reuse decisions are in [Docs/AUDIT.md](Docs/AUDIT.md).
