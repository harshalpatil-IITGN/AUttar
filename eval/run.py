"""AUttar synthetic mock smoke evaluator."""
import argparse
import json
import sys
import urllib.request

PATHS = {"ANSWER", "GUIDE", "CLARIFY", "HAND_OFF", "CANNOT_FIND"}
LANGUAGES = {"en", "hi", "hinglish"}
FIELDS = {"id", "category", "language", "question", "mock_path",
          "expected_path", "expected_source_urls", "notes"}


# 1. Read the JSONL file and reject bad records or repeated IDs
def load_dataset(path):
    cases, seen = [], set()
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"line {n}: not valid JSON ({e.msg})")
            if not isinstance(case, dict):
                raise ValueError(f"line {n}: record must be a JSON object")
            missing = FIELDS - case.keys()
            if missing:
                raise ValueError(f"line {n}: missing fields {sorted(missing)}")
            if case["language"] not in LANGUAGES:
                raise ValueError(f"line {n}: unknown language {case['language']!r}")
            if case["mock_path"] not in PATHS or case["expected_path"] not in PATHS:
                raise ValueError(f"line {n}: unknown path")
            if not isinstance(case["expected_source_urls"], list):
                raise ValueError(f"line {n}: expected_source_urls must be a list")
            if case["id"] in seen:
                raise ValueError(f"line {n}: repeated id {case['id']!r}")
            seen.add(case["id"])
            cases.append(case)
    if not cases:
        raise ValueError("dataset is empty")
    return cases


# 2. Send one question to the mock and return the raw stream text
def fetch(base_url, case, timeout=10):
    body = json.dumps({"message": case["question"], "locale": case["language"]}).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/v1/chat", data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "X-AUttar-Mock-Path": case["mock_path"]})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


# 3. Turn "event: x / data: {...}" lines into a list of (name, data)
def parse_sse(text):
    events, name, data = [], None, []
    for line in text.splitlines() + [""]:
        if line == "":
            if name or data:
                events.append((name or "message", json.loads("\n".join(data)) if data else None))
            name, data = None, []
        elif line.startswith("event:"):
            name = line[len("event:"):].strip()
        elif line.startswith("data:"):
            data.append(line[len("data:"):].strip())
    return events


def unwrap(data, key):
    """Accept either {"key": value} or the bare value."""
    return data[key] if isinstance(data, dict) and key in data else data


# 4. Check one case's events; return a list of problems (empty = pass)
def check_case(case, events):
    names = [name for name, _ in events]
    if "answer" not in names:
        return ["no answer event"]
    errors = []
    if "status" not in names or names.index("status") > names.index("answer"):
        errors.append("status did not come before answer")

    dones = [data for name, data in events if name == "done"]
    if len(dones) != 1:
        errors.append(f"expected exactly one done event, got {len(dones)}")
    elif names[-1] != "done":
        errors.append("stream does not end with done")
    elif not isinstance(dones[0], dict) or dones[0].get("outcome") != "ok":
        errors.append("done outcome is not ok")

    answer = unwrap(events[names.index("answer")][1], "answer") or {}
    sources = []
    if "sources" in names:
        sources = unwrap(events[names.index("sources")][1], "sources") or []

    if answer.get("path") != case["expected_path"]:
        errors.append(f"path {answer.get('path')} != expected {case['expected_path']}")

    urls = sorted(s.get("url") for s in sources)
    if urls != sorted(case["expected_source_urls"]):
        errors.append(f"source URLs {urls} != expected {sorted(case['expected_source_urls'])}")

    # Everything that carries a citation: claims, CLARIFY options, HAND_OFF channel
    cited = list(answer.get("claims") or []) + list(answer.get("options") or [])
    if answer.get("handoff_channel"):
        cited.append(answer["handoff_channel"])
    source_ids = {s.get("id") for s in sources}
    for item in cited:
        ids = item.get("source_ids") or []
        if not ids:
            errors.append("claim has no source_ids")
        for sid in ids:
            if sid not in source_ids:
                errors.append(f"claim cites unknown source {sid}")

    if case["expected_path"] == "CANNOT_FIND" and (cited or sources):
        errors.append("refusal must have no claims or sources")
    return errors


# 5. Run every case, then print the report
def run(cases, base_url):
    results = []
    for case in cases:
        try:
            errors = check_case(case, parse_sse(fetch(base_url, case)))
        except Exception as e:  # network or parse failure counts as a failed case
            errors = [f"request failed: {e}"]
        results.append((case, errors))
    return results


def report(results):
    print("AUttar evaluation · synthetic mock smoke")
    print("Matching a preselected fixture checks the evaluator and API wiring only.")
    print("Real AU answer quality needs independently labelled source passages.")
    for field in ("language", "category"):
        print(f"\nBy {field}:")
        tally = {}
        for case, errors in results:
            passed, failed = tally.get(case[field], (0, 0))
            tally[case[field]] = (passed + (not errors), failed + bool(errors))
        for key in sorted(tally):
            print(f"  {key:<14} passed {tally[key][0]}  failed {tally[key][1]}")
    failures = [(c, e) for c, e in results if e]
    print(f"\nTotal: {len(results) - len(failures)} passed, {len(failures)} failed")
    for case, errors in failures:
        print(f"  FAIL {case['id']}: {'; '.join(errors)}")
    return 1 if failures else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="AUttar synthetic mock smoke evaluator")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    args = parser.parse_args(argv)
    try:
        cases = load_dataset(args.dataset)
    except (OSError, ValueError) as e:
        print(f"Dataset error: {e}", file=sys.stderr)
        return 2
    return report(run(cases, args.base_url))


if __name__ == "__main__":
    sys.exit(main())