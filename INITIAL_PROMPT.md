Read AGENTS.md, Docs/PROJECT_CONTEXT.md and Docs/COLLABORATION.md. This is Phase 0: audit and plan only. Do not modify any file except the three outputs below. Do not open .env.

Context: this repo was copied from Taxbot (grounded hybrid RAG for CA/tax users) and is becoming AUttar. Reuse its generic infrastructure (hybrid retrieval, refusal logic, model registry, admin ingestion skeleton, concurrency handling) and remove the domain layer.

Produce:
1. Docs/AUDIT.md: every Taxbot module/file marked KEEP / ADAPT / REMOVE / QUARANTINE with a one-line reason. List hard-coded Taxbot/CA/tax strings, secret usage, and couplings to Pinecone, Supabase, Gemini and Nomic. Compare frontend/ and frontend-next/ and recommend which one becomes the admin console. Check .gitignore for .env*, venv/, node_modules/, scratch/, diff.txt, data/, *.pdf, dist/, build/.
2. Docs/ROADMAP.md: the 8-day plan (12-19 Dec) mapped to the four lanes and the daily gates in PROJECT_CONTEXT.md. For each task: lane, files, dependencies, acceptance test. Flag every task that blocks another lane and propose the contract, mock or fixture that removes the block.
3. Docs/PHASE1_PLAN.md: the scaffold plan. Target tree, contracts/ files to create, mock API, Makefile plus PowerShell scripts, CI workflow, per-lane AGENTS.md, local-mode setup. Ordered steps, each independently reviewable as its own PR.

Then stop. Summarise the top 5 risks, the questions you need answered, and what you need me to approve.
