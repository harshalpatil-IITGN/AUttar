"""Live crawl orchestration and the shared manual snapshot ingestion path."""

from collections import deque
import csv
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from backend.app.adapters.storage.sqlite_crawl import now

from .chunker import content, make_chunks
from .extract import NOINDEX, WORDS, extract_html, extract_pdf
from .fetcher import BLOCKED_MESSAGE, MAX_BYTES, FetchError, Response, is_challenge
from .scope import UnsafeURL


def matches_prefix(url, path_prefix):
    prefix = path_prefix.rstrip("/") or "/"
    path = urlsplit(url).path
    return prefix == "/" or path == prefix or path.startswith(prefix + "/")


def inventory_urls(file: Path, policy, scope, path_prefix: str, limit: int | None):
    seen = set()
    with file.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                url = policy.clean(row["url"])
            except UnsafeURL:
                continue
            if not matches_prefix(url, path_prefix):
                continue
            if url in seen or scope.classify(url, blog=row.get("page_type") == "blog").out_of_scope:
                continue
            seen.add(url)
            yield url, row.get("page_type") == "blog"
            if limit is not None and len(seen) >= limit:
                break


def refresh_targets(store, inventory, policy, scope, path_prefix='/', limit=None):
    """Also re-check previously indexed URLs, even when removed from the sitemap.

    Only a confirmed 404/410 or noindex retires a page; an absent sitemap entry
    or transient network failure is not sufficient evidence of deletion.
    """
    targets = list(inventory_urls(inventory, policy, scope, path_prefix, limit))
    seen = {url for url, _ in targets}
    if limit is None:
        for row in store.db.execute('SELECT url FROM crawl_pages ORDER BY url'):
            try:
                url = policy.clean(row['url'])
            except UnsafeURL:
                continue
            if url not in seen and matches_prefix(url, path_prefix) and not scope.classify(url).out_of_scope:
                targets.append((url, scope.classify(url).page_type == 'blog'))
                seen.add(url)
    return targets


def ingest_response(store, run_id, policy, scope, requested, final, response, *, blog=False,
                    manual=False, image_ocr=None):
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
    failures_before = image_ocr.stats['failed'] if image_ocr is not None else 0
    try:
        document = extract_pdf(response.body, image_ocr=image_ocr) if pdf else extract_html(response.body, final)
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
        store.save_page_links(final, [])
        store.record(run_id, requested, "noindex", canonical=canonical, **context)
        return
    classification = scope.classify(canonical, blog=blog)
    if classification.out_of_scope:
        store.record(run_id, requested, "out_of_scope", canonical=canonical, **context)
        return
    if image_ocr is not None and not pdf:
        document = image_ocr.augment(document)
    existing_ocr = store.db.execute("SELECT 1 FROM chunks WHERE url=? AND payload LIKE '%Image text (OCR)%' LIMIT 1", (canonical,)).fetchone()
    if existing_ocr and (image_ocr is None or image_ocr.stats['failed'] > failures_before):
        store.record(run_id, requested, 'failed', canonical=canonical, detail='OCR refresh unavailable; previous page retained', **context)
        return
    links = []
    for raw in document.links:
        try:
            url = policy.clean(urljoin(final, raw))
        except ValueError:
            continue
        if not scope.classify(url).out_of_scope:
            links.append(url)
    store.save_page_links(final, list(dict.fromkeys(links)))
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


def crawl(store, fetcher, scope, targets, *, follow_links=False, path_prefix="/", limit=None, progress=None,
          image_ocr=None):
    run_id = store.start("live")
    state = "completed"
    try:
        pending = deque(targets)
        seen = {url for url, _ in pending}
        processed = 0
        while pending:
            url, blog = pending.popleft()
            try:
                def validators(target):
                    # Images can change without the parent HTML's validator changing.
                    if image_ocr is not None and not urlsplit(target).path.lower().endswith('.pdf'):
                        return {}
                    if follow_links and store.page_links(target) is None:
                        return {}
                    return store.validators(target)

                fetched = fetcher.fetch(
                    url, validators=validators,
                    allowed_path=lambda target: not scope.classify(target, blog=blog).out_of_scope,
                )
                ingest_response(store, run_id, fetcher.policy, scope, url, fetched.url,
                                fetched.response, blog=blog, image_ocr=image_ocr)
                if follow_links and fetched.response.code in (200, 304):
                    for link in store.page_links(fetched.url) or ():
                        if limit is not None and len(seen) >= limit:
                            break
                        if (link not in seen and matches_prefix(link, path_prefix)
                                and not scope.classify(link).out_of_scope):
                            seen.add(link)
                            pending.append((link, False))
            except UnsafeURL:
                store.record(run_id, url, "failed", detail="Redirect left the approved crawl scope")
            except FetchError as error:
                store.record(run_id, url, error.status, detail=str(error))
                if error.status == "blocked_by_site" and fetcher.blocked:
                    state = error.status
                    break
            processed += 1
            if progress:
                progress(processed, len(pending))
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
