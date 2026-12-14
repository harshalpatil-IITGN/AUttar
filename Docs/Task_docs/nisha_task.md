# Nisha · Local evaluation smoke test

Build a development evaluation runner that checks answer paths and citations against the AUttar fixture API. You can finish this without AWS access. Use only synthetic development cases and keep the sealed test half private.

Your branch is `nisha/eval-dev-smoke`. Your draft PR base is `main`. Send Harshal the PR link, exact run commands, and sample output.

## 1. Get access and clone a clean copy

1. Sign in to GitHub with the account Harshal invited. Accept the collaborator invitation if it is pending.
2. Open [the AUtter repository](https://github.com/harshalpatil-IITGN/AUtter). If it shows a 404 while signed in, check which GitHub account received the invitation.
3. Open **Windows PowerShell** and check that Git and Python 3.11 or newer work.

```powershell
git --version
python --version
```

4. Clone into a new folder. If `AUtter` already exists in Documents, use another unused name in both commands.

```powershell
Set-Location ([Environment]::GetFolderPath('MyDocuments'))
git clone https://github.com/harshalpatil-IITGN/AUtter.git AUtter
Set-Location .\AUtter
git fetch origin
git switch -c nisha/eval-dev-smoke --track origin/nisha/eval-dev-smoke
git branch --show-current
git remote -v
```

The branch should be `nisha/eval-dev-smoke` and `origin` should point to `harshalpatil-IITGN/AUtter.git`. If the task branch is missing, check with Harshal that it was pushed. In VS Code, choose **File → Open Folder** and open the clone. Run the remaining commands from the root of that folder.

## 2. Set up Python and start the mock

Open the VS Code PowerShell terminal.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.lock
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\mock.ps1
```

The baseline check should pass 99 tests. Leave the mock running in this terminal. Open a second PowerShell terminal at the repo root and try one request.

```powershell
curl.exe -i http://127.0.0.1:8001/v1/health
$r = Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8001/v1/chat -Method Post -ContentType 'application/json' -Headers @{'X-AUttar-Mock-Path'='ANSWER'} -Body '{"message":"What does the fake savings page say?","locale":"en"}'
$r.Content
```

Expect health HTTP 200 with `fixture: true` and chat events in this order: `status`, `status`, `answer`, `sources`, `followups`, `done`. Ctrl+C in the mock terminal stops it when you finish.

## 3. Find the rules and examples

These filenames are relative to the clone. If you received this guide separately, open the paths in VS Code.

- [eval/AGENTS.md](../../eval/AGENTS.md) explains the development and sealed splits.
- [contracts/README.md](../../contracts/README.md) describes the mock requests and event order.
- [contracts/answer.schema.json](../../contracts/answer.schema.json) defines paths, claims, and source IDs.
- [contracts/chat-stream.schema.json](../../contracts/chat-stream.schema.json) defines the event payloads.
- [backend/app/mock_fixtures.py](../../backend/app/mock_fixtures.py) gives the synthetic scenarios and source URLs.
- [backend/tests/test_contract.py](../../backend/tests/test_contract.py) shows how to check the API.

## 4. Build the first development set and runner

1. Create `eval/benchmark/dev.jsonl`. Make at least six clearly synthetic cases across English (`en`), Hindi (`hi`), and Hinglish (`hinglish`). Cover a cited answer, an ambiguous question, and a refusal. Put one case on each line. Include a unique ID, category, language, question, mock selector, expected path, expected source URLs, and notes.

   ```json
   {"id":"synthetic-en-savings","category":"simple","language":"en","question":"What does our fake savings page say about statements?","mock_path":"ANSWER","expected_path":"ANSWER","expected_source_urls":["https://au-example.invalid/savings"],"notes":"Synthetic fixture for the local runner"}
   ```

2. Add `eval/run.py` with `--dataset` and `--base-url` arguments. Keep this smoke run pointed at `http://127.0.0.1:8001`. Read the JSONL and reject malformed records or repeated case IDs. Send each question as `message`, language as `locale`, and `mock_path` in the `X-AUttar-Mock-Path` header.
3. Check that status precedes answer reveal and the stream ends with exactly one successful `done` event. Compare the returned path and source URLs against the expected values. Every claim’s source IDs must resolve to returned sources. A refusal should contain no claims or sources.
4. Print a compact report with passed and failed counts by language and category. List failing case IDs with a short reason and exit nonzero when a case fails. Label the output **synthetic mock smoke**. Matching a preselected fixture checks the evaluator and API wiring. Real AU answer quality needs independently labelled source passages.
5. Add `eval/tests/test_run.py` with a valid synthetic result and a result with a wrong or missing citation. Construct the test responses in memory so pytest runs with the mock stopped.

With the mock running, execute the evaluator and tests from the repo root.

```powershell
.\.venv\Scripts\python.exe -B -m eval.run --dataset eval/benchmark/dev.jsonl --base-url http://127.0.0.1:8001
.\.venv\Scripts\python.exe -B -m pytest -q eval/tests
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

The explicit pytest command runs your evaluator tests. The project check runs the existing backend suite.

## 5. Submit a draft PR

1. Add `Docs/BENCHMARK.md` with the run command, sample synthetic output, and the checks that still need real evidence or human review. Include no credentials or sealed cases.
2. Review and commit your files.

   ```powershell
   git status --short
   git add -- eval/run.py eval/benchmark/dev.jsonl eval/tests/test_run.py Docs/BENCHMARK.md
   git diff --cached --stat
   git diff --cached --check
   git commit -m "Add a synthetic development evaluation smoke test"
   git push -u origin nisha/eval-dev-smoke
   ```

   If Git asks for your identity, set `git config user.name "Your Name"` and `git config user.email "Your GitHub commit email"` in this clone and retry the commit.

3. On GitHub, open **Pull requests → New pull request**. Select base `main` and compare `nisha/eval-dev-smoke`. Create a **draft pull request**.
4. Send Harshal the link, commands, a sample report, and the test result showing the evaluator caught a bad citation. Report AWS sign-in progress separately.
