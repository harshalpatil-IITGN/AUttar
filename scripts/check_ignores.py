"""Check repository hygiene with synthetic paths. Never read local config files."""

from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
IGNORED = (
    ".env.fixture", "backend/.envrc", "admin/.env.production",
    "venv/probe", "backend/venv/probe", ".venv/probe",
    "node_modules/probe.js", "widget/node_modules/probe.js",
    "scratch/probe.py", "backend/diff.txt", "diff.txt",
    "data/probe.json", "backend/data/probe.json", "Docs/probe.pdf",
    "widget/dist/probe.js", "admin/build/probe.html", "backend/__pycache__/probe.pyc",
    "backend/main.py", "backend/ingestion.py", "backend/database.py",
    "backend/backfill_documents.py", "backend/requirements.txt",
    "backend/supabase_table_init.sql", "backend/bm25_ollama.json",
    "backend/taxbot.db", "backend/output.txt",
    "frontend/app.py", "frontend-next/src/app/admin/page.js",
    "auttar-codex-kit/README.md",
)
ALLOWED = (".env.example", "Docs/STATUS.md", "Docs/new.md", "fixtures/probe.json", "QUARANTINE.md")


def git(*args):
    return subprocess.run(
        ["git", "--no-optional-locks", *args], cwd=ROOT, capture_output=True, text=True,
    )


def main():
    errors = []
    for path, expected in [(item, True) for item in IGNORED] + [(item, False) for item in ALLOWED]:
        result = git("check-ignore", "--no-index", "--quiet", "--", path)
        if result.returncode != (0 if expected else 1):
            errors.append(f"Ignore rule mismatch: {path}")

    tracked_ignored = git("ls-files", "--cached", "--ignored", "--exclude-standard")
    if tracked_ignored.returncode != 0 or tracked_ignored.stdout:
        errors.append("Git index contains ignored paths or could not be checked.")

    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    if any(
        not line.partition("=")[0].isidentifier() or not line.endswith("=") or line.count("=") != 1
        for line in template.splitlines() if line and not line.startswith("#")
    ):
        errors.append("Configuration template must contain names with blank values.")

    for error in errors:
        print(error)
    if errors:
        return 1
    print(f"Git hygiene passed: {len(IGNORED)} ignored, {len(ALLOWED)} eligible, blank settings template.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
