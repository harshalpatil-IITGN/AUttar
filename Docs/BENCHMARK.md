# AUttar evaluation benchmark

## Status

Synthetic mock smoke only. This run checks that the evaluator and the fixture API are wired correctly. It does **not** measure real AU answer quality. Real quality needs questions labelled against independently reviewed AU source passages.

## What it checks

For each case in `eval/benchmark/dev.jsonl`, `eval/run.py` sends the question to the loopback fixture API and checks:

- `status` arrives before the `answer` reveal
- the stream ends with exactly one `done` event with outcome `ok`
- the returned path matches the expected path
- the returned source URLs match the expected URLs
- every citation (claims, CLARIFY options, HAND_OFF channel) points to a returned source ID
- a `CANNOT_FIND` refusal has no claims and no sources

The report shows passed and failed counts by language and category, lists failing case IDs with a reason, and exits nonzero if any case fails.

## Dataset

- `eval/benchmark/dev.jsonl`: 8 synthetic development cases across `en`, `hi` and `hinglish`, covering all five paths (cited answer, guide, ambiguous, hand-off, refusal).
- The sealed test split is held privately and is not in this repository.

## How to run

From the repo root, start the mock in one terminal:

```bash
python -B -m uvicorn backend.app.mock:app --host 127.0.0.1 --port 8001
```

In a second terminal:

```bash
python -B -m eval.run --dataset eval/benchmark/dev.jsonl --base-url http://127.0.0.1:8001
python -B -m pytest -q eval/tests
```

On Windows, use `.\.venv\Scripts\python.exe` in place of `python`.

## Sample output (synthetic mock smoke)

```text
PASTE YOUR eval.run OUTPUT HERE
```

## Evaluator tests

The tests in `eval/tests/test_run.py` build responses in memory, so they run with the mock stopped. They confirm that the evaluator catches a wrong citation, a missing citation, a refusal that contains claims, and repeated case IDs.

```text
PASTE YOUR pytest OUTPUT HERE
```

## Still needs real evidence or human review

- Answer correctness and completeness on real AU pages (the mock returns preselected fixtures)
- Citation accuracy against independently labelled AU source passages
- Retrieval relevance on the live snapshot
- Unsupported-claim rate, and refusal and escalation accuracy on real questions
- Number-lock coverage for real rates, fees and dates
- Multi-turn, comparison, multi-page, typo and adversarial categories
- Human rating for English, Hindi and Hinglish
- Latency (the mock has no realistic timing)
- Sample size: these cases are few and written by the team