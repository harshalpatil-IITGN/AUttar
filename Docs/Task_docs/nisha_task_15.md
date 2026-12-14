# Nisha · Development evaluation and reviewed numeric evidence

Complete the development evaluator against the local mock and prepare source review examples for the number verifier. Use synthetic data for executable fixtures. Keep the sealed test split private.

## 1. Update your AUttar clone

If you have a clone, open PowerShell in it. For a fresh copy, sign in to GitHub, accept the collaborator invitation, and run `git clone https://github.com/harshalpatil-IITGN/AUtter.git AUtter` followed by `Set-Location .\AUtter`.

```powershell
git status --short
git fetch origin
git switch --no-track -c nisha/eval-review-citations origin/staging
git branch --show-current
```

Save or commit any existing work on its branch before switching. Open the project folder in VS Code. The [earlier evaluator guide](nisha_task.md) contains Python setup, the mock request, the SSE fields, and a sample JSONL record. Use the branch and PR base in this file.

## 2. Build the development evaluation

1. Read [eval/AGENTS.md](../../eval/AGENTS.md), [the chat contract guide](../../contracts/README.md), and [the answer schema](../../contracts/answer.schema.json).
2. Create `eval/benchmark/dev.jsonl` with at least six synthetic cases across English, Hindi, and Hinglish. Include a cited answer, an ambiguous question, and a refusal.
3. Implement `eval/run.py` as described in the earlier guide. Check event ordering and terminal status, the expected path and source URLs, and whether claim IDs resolve to returned sources. Report the results as **synthetic mock smoke**.
4. Add a test with a supported citation and a test that fails if a response references a missing or wrong source. Record the test commands and sample output in `Docs/BENCHMARK.md`.

Start the mock in one terminal:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\mock.ps1
```

From a second terminal, run:

```powershell
.\.venv\Scripts\python.exe -B -m eval.run --dataset eval/benchmark/dev.jsonl --base-url http://127.0.0.1:8001
.\.venv\Scripts\python.exe -B -m pytest -q eval/tests
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check.ps1
```

## 3. Prepare number-lock review examples

Read [contracts/fact.schema.json](../../contracts/fact.schema.json) and [backend/app/verify/number_lock.py](../../backend/app/verify/number_lock.py).

- Add a synthetic table to `Docs/BENCHMARK.md`. Show one claim that should pass and one that must fail because the same number belongs to another product or attribute. Include the product, attribute, normalized value and unit, source ID, and review state.
- If you have an approved AU source with a clear fee or rate, record the exact product, attribute, value and unit, canonical URL, and effective date if stated. Leave the chunk ID pending if it is unavailable in your clone. Note that a reviewer must match the number to the passage before it can go into the live answer path.

## 4. Submit for review

Stage the files you created under `eval/` plus `Docs/BENCHMARK.md`. Run `git diff --cached --check`, commit, and push `nisha/eval-review-citations`. Open a draft PR against `staging` with the synthetic report, test results, and reviewer notes. AWS account access can be handled separately.
