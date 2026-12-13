"""Operator entry points for AUttar crawl inventory, ingestion and reporting."""

import argparse
import json
import os
from pathlib import Path
import sys
from zipfile import BadZipFile

from backend.app.adapters.storage.sqlite_crawl import CrawlStore

from .fetcher import BLOCKED_MESSAGE, FetchError, Fetcher
from .runner import crawl, ingest_local, inventory_urls
from .scope import Scope, URLPolicy
from .sitemap import discover

ROOT = Path(__file__).resolve().parents[3]


def positive(value):
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("Limit must be positive")
    return count


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("discover", help="Inventory robots.txt and sitemap entries")
    live = commands.add_parser("run", help="Crawl the selected inventory entries")
    live.add_argument("--limit", type=positive, default=150)
    live.add_argument("--scope", default="/", help="Select a URL path prefix")
    commands.add_parser("ingest-local", help="Ingest snapshots listed in data/manual_html/manifest.csv")
    report = commands.add_parser("report", help="Show a local run report")
    report.add_argument("--run-id", type=positive)
    return cli


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if args.command == "run" and (not args.scope.startswith("/") or any(c in args.scope for c in "?#")):
        cli.error("--scope must be a URL path prefix such as /")
    try:
        data = ROOT / "data"
        if data.resolve() != data:
            raise ValueError("data must be a directory inside the project checkout")
        inventory = data / "inventory" / "sitemap_urls.csv"
        database = data / "auttar.db"
        manual = data / "manual_html"
        if any(not path.resolve().is_relative_to(data) for path in (inventory, database, manual)):
            raise ValueError("Crawl storage paths must remain inside data/")
        if args.command == "report" and not database.is_file():
            print("No crawl run found.")
            return 1
        if args.command in {"discover", "run", "ingest-local"}:
            policy = URLPolicy.from_env()
            scope = Scope.load(ROOT / "config" / "crawl_scope.yaml")
        if args.command in {"discover", "run"}:
            fetcher = Fetcher(policy, os.getenv("AUTTAR_CRAWL_CONTACT", "").strip())
        if args.command == "discover":
            counts, rejected = discover(fetcher, scope, inventory)
            print(f"Inventory wrote {sum(counts.values())} URLs to data/inventory/sitemap_urls.csv")
            for prefix, count in counts.most_common():
                print(f"{prefix}\t{count}")
            print(f"Unsafe or unapproved URLs skipped: {rejected}")
            return 0
        if args.command == "run" and not inventory.exists():
            raise ValueError("Run discover first to create data/inventory/sitemap_urls.csv")
        if args.command == "ingest-local" and not (manual / "manifest.csv").is_file():
            raise ValueError("Create data/manual_html/manifest.csv with url,file columns")
        with CrawlStore(database) as store:
            if args.command == "run":
                selected = inventory_urls(inventory, policy, scope, args.scope, args.limit)
                report = store.report(crawl(store, fetcher, scope, selected))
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
        return 0
    except FetchError as error:
        if args.command == "discover" and error.status == "blocked_by_site":
            with CrawlStore(database) as store:
                run_id = store.start("discovery")
                store.record(run_id, error.url or policy.base_url, error.status, detail=str(error))
                store.finish(run_id, error.status)
                print(f"Discovery stopped. Local run ID: {run_id}", file=sys.stderr)
        print(str(error), file=sys.stderr)
        return 2 if error.status == "blocked_by_site" else 1
    except (ValueError, OSError, BadZipFile) as error:
        print(f"Crawl command failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
