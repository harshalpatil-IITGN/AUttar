# Solo development update

As of 16 December 2026, Harshal and Codex handle implementation across all lanes.
The teammate assignments and coordination workflow below are historical.

# Collaboration and version control

## Repo setup (Harshal, about 15 minutes)
- Create a private GitHub repo. Add Siddhi, Nisha, Rishabh as collaborators (Write).
- Start a fresh `git init` (do not carry Taxbot history). Commit only after the .gitignore check and a confirmed absence of `.env`.
- Protect `main`: pull request required, 1 approving review from a code owner, CI must pass (enable after the Phase 1 CI lands), no force-push, squash merge only. Turn on secret scanning and push protection.

## Lanes: who owns what
| Lane | Owner | Paths | Others interact only through |
|---|---|---|---|
| Core | Harshal | `backend/app/domain/**`, `verify/**`, `guardrails/**`, `adapters/llm`, `adapters/embeddings`, `contracts/**`, `infra/**` | `contracts/` |
| Data | Siddhi | `backend/app/adapters/storage/**`, ingestion (`sitemap`, `fetcher`, `extractor`, `dedupe`, `chunker`, `indexer`, `scheduler`, `runs`), `Docs/DATA_MODEL.md` | storage interface, admin read endpoints |
| Eval and facts | Nisha | `eval/**`, `ingestion/facts.py`, `conflict.py`, `stale.py`, `Docs/BENCHMARK.md` | facts schema in `contracts/`, `make eval` |
| Interface | Rishabh | `widget/**`, `admin/**`, `demo/**` | OpenAPI spec and mock server |

Shared files (`pyproject.toml`, `package.json`, `Makefile`, `.env.example`, `Docs/STATUS.md`): keep edits small, rebase first. STATUS.md has one section per lane.

## Rules that remove dependencies
1. **Contracts first.** `contracts/` holds the OpenAPI spec, answer JSON schema, chunk and fact schemas, and the path enum. Only Harshal changes them (PR labelled `contract-change`, announced in chat).
2. **Nobody waits on someone else's code.** `make mock` serves a fake `/v1/chat` and admin API for the interface lane. `fixtures/` feeds ingestion. A fake LLM drives tests. Local mode needs no AWS.
3. **Share the team budget.** Use the organiser-provisioned team account in Mumbai (ap-south-1). The USD 100 limit covers all lanes and services combined. Nisha coordinates access and checks alerts. Agree on spend before starting cloud resources.
4. **Big files stay out of git.** Raw crawls, index snapshots and eval outputs go to a versioned S3 bucket. Git holds code, schemas, small fixtures, benchmark `.jsonl` and release reports.

## Daily flow
1. Pick or receive an issue. Branch: `<owner>/<area>-<topic>` from the latest `main`.
2. Small commits. Run `make check` (or `scripts/check.ps1`). Rebase on `main` before opening the PR.
3. Open a PR using the template; link the issue with `Closes #n`.
4. A code owner reviews. Target: reviews within 4 hours on working days. Squash merge.
5. Delete the branch. Update `Docs/STATUS.md` in the same PR.

Using Codex: one task per branch. In the Codex app, threads can run in separate worktrees; with the CLI use `git worktree add ../auttar-<task> <branch>`. Keep each session inside its lane.

## Asking for work and submitting it remotely
- **Request:** open a GitHub Issue with the "Work request" template: who it's for, what is needed, acceptance test, due time, links to contract or files. Assign it to the owner. Label `lane:*` and `priority:*`.
- **Accept:** the assignee comments "accepted, ETA <time>" or "need <X> first" (then label `blocked`).
- **Submit:** open a PR that closes the issue. The requester is added as reviewer, so they confirm the acceptance test passes.
- **Board:** GitHub Projects with columns Requested, In progress, In review, Done.
- **Chat** is for quick questions. Anything that creates work becomes an issue.

## Async standup
Post by 10:00 in the team chat: Done / Next / Blocked / Need from <name>. Optional 15-minute call at a fixed time.

## Freeze and release
- 18 Dec 18:00: feature freeze. After that only Harshal merges, and only bug fixes and evidence.
- Tag `v1.0.0` from `main`. Deploy only from tags. Hotfix: branch from the tag, PR, new patch tag.
- The sealed benchmark test half is run once, on the tagged build.

## Secrets
- `.env` is never committed; `.env.example` lists names only. Share secrets through a password manager, not chat or the repo.
- Add a pre-commit secret scan (gitleaks). Rotate any key that was ever pasted into chat or a prompt.

## Windows notes
- Codex CLI works best under WSL on Windows (or use the Codex app). Keep the repo inside the WSL filesystem when using WSL.
- `.gitattributes` enforces LF line endings; set `git config core.autocrlf false`.
