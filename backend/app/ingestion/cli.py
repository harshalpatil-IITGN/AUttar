"""Operator entry points for AUttar crawl inventory, ingestion and reporting."""

import argparse
from contextlib import ExitStack
from http.client import HTTPException
import json
import os
from pathlib import Path
import sys
import sqlite3
from subprocess import CalledProcessError
from zipfile import BadZipFile

from dotenv import dotenv_values

from backend.app.adapters.storage.sqlite_crawl import CrawlStore

from .fetcher import BLOCKED_MESSAGE, FetchError, Fetcher
from .runner import crawl, ingest_local, inventory_urls, refresh_targets
from .scope import Scope, URLPolicy
from .sitemap import discover
from .job_lock import corpus_job_lock

ROOT = Path(__file__).resolve().parents[3]


def crawl_contact():
    """Read only the crawler contact from .env; shell values take precedence."""
    configured = os.getenv("AUTTAR_CRAWL_CONTACT")
    if configured is not None:
        return configured.strip()
    values = dotenv_values(ROOT / ".env", interpolate=False)
    return (values.get("AUTTAR_CRAWL_CONTACT") or "").strip()


def positive(value):
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("Limit must be positive")
    return count


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    inventory = commands.add_parser("discover", help="Inventory robots.txt and sitemap entries")
    inventory.add_argument("--all-banking", action="store_true")
    for command, help_text in (
        ("plan", "Count eligible sitemap entries without fetching"),
        ("run", "Crawl the selected inventory entries into SQLite"),
        ("pipeline", "Discover, crawl into SQLite, then publish the full banking snapshot"),
    ):
        live = commands.add_parser(command, help=help_text)
        live.add_argument("--limit", type=positive)
        live.add_argument("--scope", default="/", help="Select a URL path prefix")
        if command != 'plan':
            live.add_argument('--ocr', action='store_true', help='Extract text from selected public images with local Tesseract')
        if command != "pipeline":
            live.add_argument("--all-banking", action="store_true")
    commands.add_parser("publish", help="Publish existing SQLite chunks to Pinecone and S3")
    commands.add_parser("ingest-local", help="Ingest snapshots listed in data/manual_html/manifest.csv")
    report = commands.add_parser("report", help="Show a local run report")
    report.add_argument("--run-id", type=positive)
    return cli


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if hasattr(args, "scope") and (not args.scope.startswith("/") or any(c in args.scope for c in "?#")):
        cli.error("--scope must be a URL path prefix such as /")
    stack = ExitStack()
    try:
        data = ROOT / "data"
        if data.resolve() != data:
            raise ValueError("data must be a directory inside the project checkout")
        inventory = data / "inventory" / "sitemap_urls.csv"
        database = data / "auttar.db"
        if args.command in {'discover', 'run', 'pipeline', 'publish', 'ingest-local'}:
            stack.enter_context(corpus_job_lock(data))
        manual = data / "manual_html"
        if any(not path.resolve().is_relative_to(data) for path in (inventory, database, manual)):
            raise ValueError("Crawl storage paths must remain inside data/")
        if args.command == "report" and not database.is_file():
            print("No crawl run found.")
            return 1
        all_banking = getattr(args, "all_banking", False) or args.command in {"pipeline", "publish"}
        if args.command != "report":
            policy = URLPolicy.from_env()
            scope = Scope.load(ROOT / "config" / "crawl_scope.yaml", all_banking=all_banking)
        if args.command in {"discover", "run", "pipeline"}:
            fetcher = Fetcher(policy, crawl_contact())
        if args.command in {"discover", "pipeline"}:
            counts, rejected = discover(fetcher, scope, inventory)
            print(f"Inventory wrote {sum(counts.values())} URLs to data/inventory/sitemap_urls.csv")
            for prefix, count in counts.most_common():
                print(f"{prefix}\t{count}")
            print(f"Unsafe or unapproved URLs skipped: {rejected}")
            if args.command == "discover":
                return 0
        if args.command in {"plan", "run"} and not inventory.exists():
            raise ValueError("Run discover first to create data/inventory/sitemap_urls.csv")
        if args.command == "plan":
            count = sum(1 for _ in inventory_urls(inventory, policy, scope, args.scope, args.limit))
            print(f"{count} eligible sitemap URLs. Links, robots decisions and retries are evaluated during crawl.")
            return 0
        if args.command == "publish":
            return publish(database, policy, scope)
        if args.command == "ingest-local" and not (manual / "manifest.csv").is_file():
            raise ValueError("Create data/manual_html/manifest.csv with url,file columns")
        with CrawlStore(database) as store:
            if args.command in {"run", "pipeline"}:
                limit = args.limit if all_banking else min(args.limit or 150, scope.page_limit)
                selected = refresh_targets(store, inventory, policy, scope, args.scope, limit)
                if not selected:
                    raise ValueError("No eligible sitemap URLs matched the requested scope.")
                print(f"Starting crawl with {len(selected)} sitemap URLs.", flush=True)
                from .image_ocr import ImageOCR
                ocr = ImageOCR(fetcher) if args.ocr else None
                report = store.report(crawl(store, fetcher, scope, selected, follow_links=all_banking,
                                            path_prefix=args.scope, limit=limit,
                                            progress=crawl_progress, image_ocr=ocr))
                if ocr is not None:
                    report['image_ocr'] = ocr.stats
            elif args.command == "ingest-local":
                report = store.report(ingest_local(store, policy, scope, manual))
            else:
                report = store.report(args.run_id)
            if report is None:
                print("No crawl run found.")
                return 1
            print(json.dumps(report, indent=2, ensure_ascii=True))
            if report["run_status"] == "blocked_by_site":
                print(BLOCKED_MESSAGE, file=sys.stderr)
                return 2
        return publish(database, policy, scope) if args.command == "pipeline" else 0
    except FetchError as error:
        if args.command in {"discover", "pipeline"} and error.status == "blocked_by_site":
            with CrawlStore(database) as store:
                run_id = store.start("discovery")
                store.record(run_id, error.url or policy.base_url, error.status, detail=str(error))
                store.finish(run_id, error.status)
                print(f"Discovery stopped. Local run ID: {run_id}", file=sys.stderr)
        print(str(error), file=sys.stderr)
        return 2 if error.status == "blocked_by_site" else 1
    except (ValueError, OSError, RuntimeError, HTTPException, sqlite3.Error, CalledProcessError, BadZipFile) as error:
        print(f"Crawl command failed: {error}", file=sys.stderr)
        return 1
    finally:
        stack.close()


def publish(database, policy, scope):
    from scripts.publish_snapshot import publish_database

    if not database.is_file():
        raise ValueError("Run a crawl or ingest-local before publishing.")
    publish_database(database, policy, scope)
    return 0


def crawl_progress(processed, pending):
    if processed % 50 == 0 or not pending:
        print(f"Crawl processed {processed} URLs, {pending} queued.", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
