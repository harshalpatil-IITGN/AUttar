"""Synthetic Phase 2A fixtures. Every transport is injected and offline."""

import csv
from pathlib import Path
from urllib.parse import urlsplit

import pymupdf
import pytest

from backend.app.adapters.storage.sqlite_crawl import CrawlStore
from backend.app.index_contract import chunk_prefix
from backend.app.ingestion.extract import extract_html, extract_pdf
from backend.app.ingestion.fetcher import FetchError, Fetcher, Response
from backend.app.ingestion.runner import crawl, ingest_local, inventory_urls
from backend.app.ingestion.scope import Scope, UnsafeURL, URLPolicy
from backend.app.ingestion.sitemap import discover

from test_contract import assert_schema

BASE = "https://primary.fixture.invalid"
ALIAS = "https://alias.fixture.invalid"
SAVINGS = BASE + "/savings"
TEST_POLICY = URLPolicy(BASE, frozenset({urlsplit(BASE).hostname, urlsplit(ALIAS).hostname}))
CONFIG = Path(__file__).resolve().parents[2] / "config" / "crawl_scope.yaml"


def html(text="Synthetic fixture savings policy for the offline test", canonical="", extra=""):
    return (
        f'<html><head><title>Fake AUttar fixture</title>{canonical}</head>'
        f'<body><nav>Fake nav discard</nav><main><h1 id="fixture">Fake Savings</h1>'
        f'<p>{text}</p>{extra}</main><footer>Fake footer discard</footer></body></html>'
    ).encode()


def reply(body, **headers):
    return Response(200, headers, body)


class SyntheticTransport:
    def __init__(self, routes):
        self.routes = routes
        self.requests = []
        self.clock = 0.0

    def sleep(self, seconds):
        self.clock += seconds

    def __call__(self, url, headers, timeout):
        self.requests.append((url, headers.copy(), self.clock))
        assert timeout == 15
        entry = self.routes[url]
        if isinstance(entry, list):
            return entry.pop(0)
        return entry


@pytest.fixture
def scope():
    result = Scope.load(CONFIG)
    result.short_words = 3
    return result


def fake_fetcher(routes, *, robots=b"User-agent: *\nDisallow:"):
    transport = SyntheticTransport({BASE + "/robots.txt": reply(robots), **routes})
    return Fetcher(TEST_POLICY, "fixture@example.invalid", transport=transport,
                   now=lambda: transport.clock, sleep=transport.sleep), transport


def run_urls(store, fetcher, scope, *urls):
    return store.report(crawl(store, fetcher, scope, ((url, False) for url in urls)))


def test_banking_crawl_follows_safe_links_after_conditional_refresh(tmp_path):
    scope = Scope.load(CONFIG, all_banking=True)
    scope.short_words = 3
    root = BASE + "/business-banking"
    linked = root + "/trade-services"
    bad = root + "/reset-password"
    routes = {
        root: [reply(html(extra=f'<a href="{linked}">Trade</a><a href="{bad}">Login</a>'), etag='"a"'),
               Response(304, {}, b"")],
        linked: reply(html("Different verified synthetic content for business trade services",
                           extra=f'<a href="{root}">Back</a>')),
    }
    fetcher, transport = fake_fetcher(routes)
    with CrawlStore(tmp_path / "auttar.db") as store:
        for _ in range(2):
            report = store.report(crawl(store, fetcher, scope, [(root, False)], follow_links=True))
            assert report["total"] == 2
    assert [url for url, _, _ in transport.requests] == [BASE + "/robots.txt", root, linked, root, linked]
    assert transport.requests[3][1]["If-None-Match"] == '"a"'


def test_sitemap_only_discovers_metadata_and_excludes_blog(tmp_path, scope):
    index = (
        f"<sitemapindex><sitemap><loc>{BASE}/savings-sitemap.xml</loc></sitemap>"
        f"<sitemap><loc>{BASE}/blog-sitemap.xml</loc></sitemap></sitemapindex>"
    ).encode()
    def sitemap(*urls):
        return ("<urlset>" + "".join(f"<url><loc>{url}</loc><lastmod>2026-01-01</lastmod></url>"
                                   for url in urls) + "</urlset>").encode()

    fetcher, transport = fake_fetcher(
        {BASE + "/sitemap-index.xml": reply(index),
         BASE + "/savings-sitemap.xml": reply(sitemap(SAVINGS, SAVINGS + "/login")),
         BASE + "/blog-sitemap.xml": reply(sitemap(BASE + "/blog/savings-guide"))},
        robots=f"User-agent: *\nDisallow:\nSitemap: {BASE}/sitemap-index.xml".encode(),
    )
    path = tmp_path / "sitemap_urls.csv"
    counts, unsafe = discover(fetcher, scope, path)
    assert counts == {"/savings": 1, "/blog": 1}
    assert unsafe == 1
    with path.open(encoding="utf-8", newline="") as handle:
        rows = {row["url"]: row for row in csv.DictReader(handle)}
    assert rows[BASE + "/blog/savings-guide"]["page_type"] == "blog"
    assert rows[BASE + "/blog/savings-guide"]["out_of_scope"] == "true"
    assert list(inventory_urls(path, TEST_POLICY, scope, "/", 150)) == [(SAVINGS, False)]
    assert all(url.endswith((".xml", "robots.txt")) for url, _, _ in transport.requests)


def test_wider_banking_scope_ingests_selected_procedure_blog(tmp_path, scope):
    selected = BASE + '/blogs/how-to-cancel-a-credit-card'
    unrelated = BASE + '/blogs/team-celebration'
    inventory = tmp_path / 'urls.csv'
    inventory.write_text(f'url,page_type\n{selected},blog\n{unrelated},blog\n', encoding='utf-8')
    banking = Scope.load(CONFIG, all_banking=True)
    banking.short_words = 3
    assert scope.classify(selected).out_of_scope
    assert banking.classify(selected).tier == 3
    assert list(inventory_urls(inventory, TEST_POLICY, banking, '/', None)) == [(selected, True)]
    fetcher, transport = fake_fetcher({selected: reply(html('Synthetic cancellation guide with public steps.'))})
    with CrawlStore(tmp_path / 'auttar.db') as store:
        run = crawl(store, fetcher, banking, [(selected, True)])
        assert store.report(run)['statuses'] == {'ok': 1}
        chunks = store.chunks()
        assert chunks and all(chunk['url'] == selected and chunk['tier'] == 3 for chunk in chunks)
        for chunk in chunks:
            assert_schema(chunk, 'chunk.schema.json')
    assert unrelated not in [url for url, _, _ in transport.requests]


def test_sitemap_cannot_redirect_to_content(tmp_path, scope):
    fetcher, transport = fake_fetcher({
        BASE + "/sitemap.xml": Response(302, {"location": SAVINGS}, b""),
    })
    with pytest.raises(UnsafeURL):
        discover(fetcher, scope, tmp_path / "inventory.csv")
    assert SAVINGS not in [url for url, _, _ in transport.requests]


@pytest.mark.parametrize("unsafe", [
    "https://offsite.fixture.invalid/savings", BASE + "/savings/login", BASE + "/apply/savings",
    SAVINGS + "?session_id=example", SAVINGS + "/%252e%252e/login", BASE + "/savings/customer-portal",
])
def test_forbidden_redirect_never_reaches_destination(unsafe):
    fetcher, transport = fake_fetcher({SAVINGS: Response(302, {"location": unsafe}, b"")})
    with pytest.raises(UnsafeURL):
        fetcher.fetch(SAVINGS)
    assert len(transport.requests) == 2


def test_canonical_ids_match_across_approved_redirect_hosts(tmp_path, scope):
    alias_url = ALIAS + "/savings"
    routes = {
        ALIAS + "/robots.txt": Response(301, {"location": BASE + "/robots.txt"}, b""),
        alias_url: Response(301, {"location": SAVINGS + "?utm_source=fixture"}, b""),
        SAVINGS: reply(html(canonical='<link rel="canonical" href="/savings/overview">')),
    }
    fetcher, _ = fake_fetcher(routes)
    ids = []
    for file, target in (("alias.db", alias_url), ("base.db", SAVINGS)):
        with CrawlStore(tmp_path / file) as store:
            report = run_urls(store, fetcher, scope, target)
            chunks = store.chunks()
            ids.append([item["id"] for item in chunks])
            assert all(item["url"] == SAVINGS + "/overview" for item in chunks)
            for item in chunks:
                assert_schema(item, "chunk.schema.json")
            if target == alias_url:
                assert report["statuses"] == {"redirected": 1}
    assert ids[0] == ids[1] == [chunk_prefix(SAVINGS + "/overview") + "1"]


def test_duplicate_noindex_accordion_table_and_short_page(tmp_path, scope):
    faq = ('<details id="faq"><summary>Fixture question</summary><p>Fake accordion answer is visible '
           'to the extractor even when collapsed.</p></details>'
           '<table><tr><th>Fixture field</th><th>Fixture value</th></tr>'
           '<tr><td>Fake amount</td><td>100</td></tr></table>')
    document = html(extra=faq)
    fetcher, _ = fake_fetcher({
        SAVINGS: reply(document), SAVINGS + "/copy": reply(document),
        SAVINGS + "/hidden": reply(html(canonical='<meta name="robots" content="noindex">')),
        SAVINGS + "/short": reply(html(text="Tiny")),
    })
    with CrawlStore(tmp_path / "test.db") as store:
        report = run_urls(store, fetcher, scope, SAVINGS, SAVINGS + "/copy",
                          SAVINGS + "/hidden", SAVINGS + "/short")
        assert report["statuses"] == {"duplicate": 1, "noindex": 1, "ok": 1, "short_text": 1}
        chunks = store.chunks()
        text = "\n".join(item["text"] for item in chunks)
        assert "Fake accordion answer" in text and "Fake nav discard" not in text
        table = next(item["text"] for item in chunks if "| Fixture field |" in item["text"])
        assert "| Fake amount | 100 |" in table
        assert report["short_text_pages"] == [SAVINGS + "/short"]
        assert all(item["url"] == SAVINGS for item in chunks)


def test_conditional_changed_page_and_removed_page(tmp_path, scope):
    routes = {SAVINGS: [
        reply(html(extra="<h2>Old section</h2><p>Only in the old version.</p>"),
              etag='"fake-v1"', **{"last-modified": "Thu, 01 Jan 2026 00:00:00 GMT"}),
        Response(304, {}, b""),
        reply(html("Fake replacement text available to the test"), etag='"fake-v2"'),
        Response(410, {}, b""),
    ]}
    fetcher, transport = fake_fetcher(routes)
    with CrawlStore(tmp_path / "test.db") as store:
        assert run_urls(store, fetcher, scope, SAVINGS)["chunks_written"] == 2
        assert run_urls(store, fetcher, scope, SAVINGS)["statuses"] == {"unchanged": 1}
        assert transport.requests[-1][1]["If-None-Match"] == '"fake-v1"'
        assert transport.requests[-1][1]["If-Modified-Since"] == "Thu, 01 Jan 2026 00:00:00 GMT"
        assert run_urls(store, fetcher, scope, SAVINGS)["chunks_written"] == 1
        assert len(store.chunks()) == 1 and "replacement" in store.chunks()[0]["text"]
        assert run_urls(store, fetcher, scope, SAVINGS)["statuses"] == {"tombstoned": 1}
        assert store.chunks() == []


def test_robots_and_backoff(tmp_path, scope):
    blocked = SAVINGS + "/blocked"
    fetcher, transport = fake_fetcher(
        {SAVINGS: [Response(503, {}, b""), Response(502, {}, b""), reply(html())]},
        robots=b"User-agent: AUttarBot\nDisallow: /savings/blocked\nCrawl-delay: 3\n",
    )
    with CrawlStore(tmp_path / "test.db") as store:
        assert run_urls(store, fetcher, scope, blocked, SAVINGS)["statuses"] == {
            "blocked_by_robots": 1, "ok": 1,
        }
    assert [url for url, _, _ in transport.requests].count(SAVINGS) == 3
    assert all(y[2] - x[2] >= 3 for x, y in zip(transport.requests, transport.requests[1:]))
    assert "AUttarBot/0.1" in transport.requests[0][1]["User-Agent"]


@pytest.mark.parametrize("blocked", [
    Response(403, {}, b"fixture denial"), Response(429, {}, b"fixture throttle"),
    reply(b"<title>Just a moment</title><p>Synthetic challenge</p>"), reply(b" "),
])
def test_site_block_trips_breaker(tmp_path, scope, blocked):
    fetcher, transport = fake_fetcher({SAVINGS: blocked})
    with CrawlStore(tmp_path / "test.db") as store:
        report = run_urls(store, fetcher, scope, SAVINGS, SAVINGS + "/never-called")
    assert report["run_status"] == "blocked_by_site"
    assert report["statuses"] == {"blocked_by_site": 1}
    assert "ask the organisers" in report["failures"][0]["detail"]
    assert len(transport.requests) == 2


def pdf_fixture():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((65, 40), "Synthetic FAQ PDF fixture.")
        for x in (60, 160, 260):
            page.draw_line((x, 60), (x, 120))
        for y in (60, 90, 120):
            page.draw_line((60, y), (260, y))
        for position, text in (
            ((65, 78), "Fake field"), ((165, 78), "Fake value"),
            ((65, 108), "Example"), ((165, 108), "100"),
        ):
            page.insert_text(position, text)
        return doc.tobytes()


def test_manual_snapshots_preserve_pdf_table_and_block_path_escape(tmp_path, scope):
    directory = tmp_path / "manual_html"
    directory.mkdir()
    (directory / "fake.html").write_bytes(html())
    pdf = pdf_fixture()
    (directory / "fake.pdf").write_bytes(pdf)
    assert any(block.table and "Fake field" in block.text for block in extract_pdf(pdf).blocks)
    (directory / "manifest.csv").write_text(
        f"url,file\n{ALIAS}/savings,fake.html\n{BASE}/savings-fees.pdf,fake.pdf\n"
        f"{BASE}/savings/escape,../forbidden.html\n", encoding="utf-8")
    with CrawlStore(tmp_path / "test.db") as store:
        report = store.report(ingest_local(store, TEST_POLICY, scope, directory))
        assert report["source"] == "manual_snapshot"
        assert report["statuses"] == {"failed": 1, "ok": 2}
        assert report["pdfs"] == 1
        assert any(item["url"] == SAVINGS for item in store.chunks())
        tables = [item for item in store.chunks() if "| Fake field |" in item["text"]]
        assert len(tables) == 1 and tables[0]["section_anchor"] == "page=1"
        assert "| Example | 100 |" in tables[0]["text"]
        for item in store.chunks():
            assert_schema(item, "chunk.schema.json")

def test_near_duplicates_do_not_hide_a_changed_amount(tmp_path, scope):
    passage = " ".join(f"synthetic fixture token {letter}" for letter in "abcdefghijklmnopqrstuvwxyz")
    fetcher, _ = fake_fetcher({
        SAVINGS: reply(html(passage + " Fixture amount 100.")),
        SAVINGS + "/almost": reply(html(passage + " Fixture amount 100. Small edit.")),
        SAVINGS + "/changed-amount": reply(html(passage + " Fixture amount 200.")),
    })
    with CrawlStore(tmp_path / "test.db") as store:
        report = run_urls(store, fetcher, scope, SAVINGS, SAVINGS + "/almost", SAVINGS + "/changed-amount")
        assert report["statuses"] == {"duplicate": 1, "ok": 2}
        assert len(store.chunks()) == 2


def test_redirect_retires_old_canonical_chunks(tmp_path, scope):
    new = SAVINGS + "/new"
    fetcher, transport = fake_fetcher({
        SAVINGS: [
            reply(html(), etag='"old"'),
            Response(301, {"location": new}, b""),
            Response(301, {"location": new}, b""),
        ],
        new: [reply(html(), etag='"new"'), Response(304, {}, b"")],
    })
    with CrawlStore(tmp_path / "test.db") as store:
        assert run_urls(store, fetcher, scope, SAVINGS)["statuses"] == {"ok": 1}
        assert run_urls(store, fetcher, scope, SAVINGS)["statuses"] == {"redirected": 1}
        assert [item["url"] for item in store.chunks()] == [new]
        assert store.db.execute("SELECT reason FROM crawl_tombstones WHERE url=?", (SAVINGS,)).fetchone()[0] == "redirected"
        assert run_urls(store, fetcher, scope, SAVINGS)["statuses"] == {"unchanged": 1}
        assert transport.requests[-1][1]["If-None-Match"] == '"new"'
