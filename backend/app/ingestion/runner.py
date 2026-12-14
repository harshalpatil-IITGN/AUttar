"""Live crawl orchestration and the shared manual snapshot ingestion path."""

import csv
from pathlib import Path
from urllib.parse import urlsplit

from backend.app.adapters.storage.sqlite_crawl import now

from .chunker import content, make_chunks
from .extract import NOINDEX, WORDS, extract_html, extract_pdf
from .fetcher import BLOCKED_MESSAGE, MAX_BYTES, FetchError, Response, is_challenge
from .scope import UnsafeURL


def inventory_urls(file: Path, policy, scope, path_prefix: str, limit: int):
    prefix = path_prefix.rstrip("/") or "/"
    seen = set()
    with file.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                url = policy.clean(row["url"])
            except UnsafeURL:
                continue
            path = urlsplit(url).path
            if prefix != "/" and path != prefix and not path.startswith(prefix + "/"):
                continue
            if url in seen or scope.classify(url, blog=row.get("page_type") == "blog").out_of_scope:
                continue
            seen.add(url)
            yield url, row.get("page_type") == "blog"
            if len(seen) >= min(limit, scope.page_limit):
                break


def ingest_response(store, run_id, policy, scope, requested, final, response, *, blog=False,
                    manual=False):
    redirected = final != requested
    headers = dict(response.headers)
    pdf = (response.body.startswith(b"%PDF-") or urlsplit(final).path.lower().endswith(".pdf")
           or headers.get("content-type", "").lower().startswith("application/pdf"))
    context = {"redirected": redirected, "pdf": pdf}
    if response.code == 304:
        resource = store.resource(final)
        if resource is None:
            raise FetchError("failed", "Unexpected HTTP 304 without a stored page")
        store.record(run_id, requested, "unchanged", canonical=resource["canonical_url"], **context)
        return
    if response.code in (404, 410):
        if store.disappear(final):
            store.record(run_id, requested, "tombstoned", canonical=final, **context)
            return
        raise FetchError("failed", f"HTTP {response.code} and no indexed canonical page")
    if response.code != 200:
        raise FetchError("failed", f"HTTP {response.code}")
    if not response.body.strip() or is_challenge(response):
        raise FetchError("blocked_by_site", BLOCKED_MESSAGE)
    if pdf and not response.body.startswith(b"%PDF-"):
        raise FetchError("failed", "Expected a PDF document")
    try:
        document = extract_pdf(response.body) if pdf else extract_html(response.body, final)
    except (RuntimeError, ValueError) as error:
        raise FetchError("failed", f"Document extraction failed ({type(error).__name__})") from None

    host = urlsplit(policy.base_url if manual else final).hostname
    # The redirect target determines the host. A safe canonical tag can refine its path.
    canonical = policy.canonical(final, host=host)
    if document.canonical:
        try:
            tagged = policy.canonical(document.canonical, host=host)
        except UnsafeURL:
            pass
        else:
            if not scope.classify(tagged, blog=blog).out_of_scope:
                canonical = tagged

    if document.noindex or NOINDEX.search(headers.get("x-robots-tag", "")):
        if canonical == final:
            store.disappear(canonical, "noindex")
        store.record(run_id, requested, "noindex", canonical=canonical, **context)
        return
    classification = scope.classify(canonical, blog=blog)
    if classification.out_of_scope:
        store.record(run_id, requested, "out_of_scope", canonical=canonical, **context)
        return
    text = content(document)
    body_word_count = sum(len(WORDS.findall(block.text)) for block in document.blocks)
    if not body_word_count or (not pdf and body_word_count < scope.short_words):
        store.record(run_id, requested, "short_text", canonical=canonical, **context)
        return
    chunks = make_chunks(document, canonical, classification, now())
    status, stored_url, count = store.save(
        canonical, final, headers, text, chunks, redirected_from=requested if redirected else None,
    )
    if redirected and status == "ok":
        status = "redirected"
    store.record(run_id, requested, status, canonical=stored_url, chunk_count=count, **context)


def crawl(store, fetcher, scope, targets):
    run_id = store.start("live")
    state = "completed"
    try:
        for url, blog in targets:
            try:
                fetched = fetcher.fetch(
                    url, validators=store.validators,
                    allowed_path=lambda target: not scope.classify(target, blog=blog).out_of_scope,
                )
                ingest_response(store, run_id, fetcher.policy, scope, url, fetched.url,
                                fetched.response, blog=blog)
            except UnsafeURL:
                store.record(run_id, url, "failed", detail="Redirect left the approved crawl scope")
            except FetchError as error:
                store.record(run_id, url, error.status, detail=str(error))
                if error.status == "blocked_by_site":
                    state = error.status
                    break
    except BaseException:
        state = "interrupted"
        raise
    finally:
        store.finish(run_id, state)
    return run_id


def ingest_local(store, policy, scope, directory: Path):
    run_id = store.start("manual_snapshot")
    state = "completed"
    try:
        root = directory.resolve()
        manifest = (root / "manifest.csv").resolve()
        if manifest.parent != root:
            raise ValueError("Manifest must be inside data/manual_html")
        with manifest.open(encoding="utf-8-sig", newline="") as handle:
            rows = csv.DictReader(handle)
            if not {"url", "file"}.issubset(rows.fieldnames or []):
                raise ValueError("Manual manifest requires url,file columns")
            for row in rows:
                safe_url = "(unsafe URL omitted)"
                try:
                    safe_url = policy.clean(row["url"])
                    if scope.classify(safe_url).out_of_scope:
                        store.record(run_id, safe_url, "out_of_scope")
                        continue
                    path = (root / row["file"]).resolve()
                    if not path.is_relative_to(root) or path.suffix.lower() not in {".html", ".htm", ".pdf"}:
                        raise FetchError("failed", "Manual file must be HTML or PDF inside data/manual_html")
                    with path.open("rb") as source:
                        data = source.read(MAX_BYTES + 1)
                    if len(data) > MAX_BYTES:
                        raise FetchError("failed", "Manual file exceeded the size cap")
                    headers = {"content-type": "application/pdf"} if path.suffix.lower() == ".pdf" else {}
                    ingest_response(store, run_id, policy, scope, safe_url, safe_url,
                                    Response(200, headers, data), manual=True)
                except UnsafeURL:
                    store.record(run_id, safe_url, "failed", detail="URL rejected by crawl policy")
                except OSError:
                    store.record(run_id, safe_url, "failed", detail="Cannot open the manual snapshot file")
                except FetchError as error:
                    store.record(run_id, safe_url, error.status, detail=str(error))
    except BaseException:
        state = "interrupted"
        raise
    finally:
        store.finish(run_id, state)
    return run_id
