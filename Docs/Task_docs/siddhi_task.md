# Siddhi · crawl chunk QA task

Build a read-only report that checks the SQLite chunks produced by Phase 2A. Your work branch is `siddhi/data-chunk-qa`. Its PR base is `main`. send draft PR link, sample output, and tests. The first version uses synthetic SQLite data, so you can do it without Harshal’s crawl database or an AU site request.

## 1. Get access and clone a fresh copy

1. Sign in to GitHub with the account Harshal invited. Accept the collaborator invitation if GitHub shows one.
2. Open [the AUtter repository](https://github.com/harshalpatil-IITGN/AUtter). If it shows a 404 while you are signed in, confirm that you accepted the invitation for the correct account.
3. Open **Windows PowerShell**. Check Git, Python 3.11 or newer.

```powershell
git --version
python --version
```

4. Clone into a new folder. Pick another unused folder name if `AUtter` already exists in Documents.

```powershell
Set-Location ([Environment]::GetFolderPath('MyDocuments'))
git clone https://github.com/harshalpatil-IITGN/AUtter.git AUtter
Set-Location .\AUtter
git fetch origin
git switch -c siddhi/data-chunk-qa --track origin/siddhi/data-chunk-qa
git branch --show-current
git remote -v
```

The current branch should be `siddhi/data-chunk-qa` and `origin` should end in `harshalpatil-IITGN/AUtter.git`. If Git cannot find the remote branch, check that Harshal has published the task branch. Open the cloned AUtter folder in VS Code using **File → Open Folder**.

## 2. Set up Python and check the baseline

In the VS Code terminal, select PowerShell and run these commands from the root of your new clone.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.lock
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

The check should end with a passing pytest summary. These commands use the virtual environment directly, so activation is optional. Keep the terminal output handy for your PR.

## 3. Find the data code and contract

Read these paths in VS Code from your clone. If you received this guide separately, use the paths as filenames relative to the AUtter folder.

- [backend/AGENTS.md](../../backend/AGENTS.md) for storage and canonical chunk IDs.
- [backend/app/adapters/storage/sqlite_crawl.py](../../backend/app/adapters/storage/sqlite_crawl.py) for the SQL schema and the `chunks` table. It stores `id`, `url`, `tier`, and a JSON string in `payload`.
- [contracts/chunk.schema.json](../../contracts/chunk.schema.json) for the required metadata and valid tier values.
- [backend/app/index_contract.py](../../backend/app/index_contract.py) for `chunk_prefix(url)`.
- [backend/tests/test_ingestion.py](../../backend/tests/test_ingestion.py) for examples of creating a temporary SQLite database and explicitly synthetic pages.

The real data lives under `data/` on Harshal’s machine and is Git-ignored. A fresh clone may have no `data/auttar.db`, which is expected for this assignment.

## 4. Implement the read-only report

1. Create `backend/app/ingestion/chunk_qa.py`. Use the Python standard library and the existing chunk schema. Add a CLI argument named `--db` that accepts the path to a SQLite file.
2. Open the file with SQLite URI mode `mode=ro`. If the file or `chunks` table is missing, return a readable error and a nonzero exit code. Read the rows in stable ID order and parse each `payload` as JSON.
3. Report counts by `product` and `tier`, plus the total chunk count. Check that the JSON matches the chunk schema. For an invalid row, count it as an issue and continue where possible.
4. Check that each payload ID uses `chunk_prefix(url)` followed by a positive chunk ordinal and that the payload ID, URL and tier match the SQLite row. Inspect repeated **payload IDs** across rows. The SQLite primary key already prevents duplicate row IDs.
5. Count missing section anchors and unusually short chunk text as review warnings. Pick and document a word-count threshold. Explain that a blank anchor can come from a legitimate page with no heading ID. Count chunk text locally and output IDs and issue categories only, with no passage text.
6. Print a small JSON report. Use exit code `0` if the database can be checked and has no integrity errors, `1` for invalid rows or mismatched IDs, and a nonzero exit code for an unreadable database. A missing section anchor by itself is a warning.

## 5. Test it using synthetic data

1. Create `backend/tests/test_chunk_qa.py`. Use pytest’s `tmp_path` to create an isolated SQLite fixture with the same columns as the ingestion store. Use a fake URL such as `https://au-example.invalid/savings` and write clearly labelled synthetic text.
2. Include a clean fixture, a wrong URL/ID prefix, a repeated payload ID or row/payload mismatch, and a blank anchor. Confirm the clean fixture reports the expected product and tier counts, the broken fixture fails, and the blank anchor appears as a warning.
3. From the repo root, run:

   ```powershell
   .\.venv\Scripts\python.exe -B -m pytest -q backend/tests/test_chunk_qa.py
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
   ```

4. Create `Docs/DATA_MODEL.md` or add a QA section if the file exists. Show the exact command below, a small example JSON report from synthetic data, and which warnings require human review.

   ```powershell
   .\.venv\Scripts\python.exe -B -m backend.app.ingestion.chunk_qa --db .\data\auttar.db
   ```

   That command is for Harshal’s existing crawl database. Your test can use its own temporary database for the morning handoff.

## 6. Submit a draft PR

From the repo root:

```powershell
git status --short
git add -- backend/app/ingestion/chunk_qa.py backend/tests/test_chunk_qa.py Docs/DATA_MODEL.md
git diff --cached --stat
git diff --cached --check
git commit -m "Add a read-only crawl chunk quality report"
git push -u origin siddhi/data-chunk-qa
```

If Git requests your identity, set `git config user.name "Your Name"` and `git config user.email "Your GitHub commit email"` in this clone, then retry the commit.

On GitHub, open **Pull requests → New pull request**. Select base `main` and compare `siddhi/data-chunk-qa`. Create a **draft pull request** with the pytest output, a sample report from synthetic data, and the command Harshal can run on the real local database. Share the link with Harshal for review.
