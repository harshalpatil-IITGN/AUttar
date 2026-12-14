# Siddhi · Crawl run record and demo checklist

Create a compact handoff document that lets the team reproduce the demo and understand which crawl evidence is ready to use. Put it in `Docs/CRAWL_REVIEW.md`. Use the project’s existing run summary and documented commands. Send Harshal the draft PR link and note any items that still need a response from the team or organisers.

## 1. Open your AUttar clone

Use PowerShell in your AUttar folder. If you need a fresh clone, accept the GitHub collaborator invitation first and run:

```powershell
git clone https://github.com/harshalpatil-IITGN/AUtter.git AUtter
Set-Location .\AUtter
```

From the repo root, fetch staging and create your branch:

```powershell
git status --short
git fetch origin
git switch --no-track -c siddhi/docs-crawl-review origin/staging
git branch --show-current
```

If you have edits from another task, commit or stash them on that branch before switching.

## 2. Gather the record

Open these files from the root of your clone:

- [Docs/STATUS.md](../STATUS.md) for the reported first live crawl.
- [Docs/PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md) for approved-source and data-handling rules.
- [Docs/ROADMAP.md](../ROADMAP.md) for the gates and demo evidence.
- [config/crawl_scope.yaml](../../config/crawl_scope.yaml) for the current selection rules.
- [scripts/crawl.ps1](../../scripts/crawl.ps1) and [contracts/README.md](../../contracts/README.md) for the commands.

Start the record with the confirmed summary: **live run 1, 150 URL outcomes, 3,328 chunks stored**. If you have access to the saved run report, also record its outcome counts and how many PDFs were found. Mark any unavailable value as **needs verification**. Use URL and chunk ID references where needed. Keep passage text, raw crawl files, credentials, and the SQLite database out of the PR.

## 3. Write the handoff

In `Docs/CRAWL_REVIEW.md`, include:

1. **Run record.** Note the run ID, source, total outcomes, stored chunk count, and where the local report is stored. Give the command the database owner can use to reproduce the counts.

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\crawl.ps1 report -RunId 1
   ```

2. **Source review.** Make a table with columns for source URL, product, chunk ID if known, and review note. List the Aarambh Savings Account demo page, then add rows for verified findings from the saved report if available. A missing heading anchor is a review item. Record redirect or short-text follow-up separately from successful pages.
3. **Demo evidence checklist.** List the mock health check, one cited answer, one safe refusal, and one synthetic sensitive-input test. For each, record the expected result and where to find the project instructions.
4. **Open items.** Record the review or approval needed and the owner. If the live report is unavailable in your clone, mark that check as pending. The cloned repo intentionally contains the scripts and synthetic fixtures, while the crawl database is local to the operator.

## 4. Submit your notes

From the repo root:

```powershell
git add -- Docs/CRAWL_REVIEW.md
git diff --cached --check
git diff --cached --stat
git commit -m "Document crawl evidence and demo checks"
git push -u origin siddhi/docs-crawl-review
```

Open a draft PR with base `staging` and compare `siddhi/docs-crawl-review`. Include the source files you checked and the items that still need verification. Share the draft PR link with Harshal.
