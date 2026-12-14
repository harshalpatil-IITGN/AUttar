"""Build a sitemap inventory without fetching any listed pages."""

from collections import Counter, deque
import csv
from dataclasses import asdict
import gzip
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from .fetcher import FetchError, MAX_BYTES
from .scope import UnsafeURL

FIELDS = ("url", "lastmod", "path_prefix", "product", "page_type", "tier", "out_of_scope")


def sitemap_path(url: str) -> bool:
    return bool(re.search(r"\.xml(?:\.gz)?$", urlsplit(url).path, re.I))


def node_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def discover(fetcher, scope, file: Path):
    robots = fetcher.robots_for(fetcher.policy.base_url)
    sitemap_urls = robots.site_maps() or [fetcher.policy.base_url + "/sitemap.xml"]
    pending = deque((url, False) for url in sitemap_urls)
    seen = set()
    pages = {}
    excluded_unsafe = 0
    while pending:
        raw, blog = pending.popleft()
        try:
            url = fetcher.policy.clean(raw)
        except UnsafeURL:
            excluded_unsafe += 1
            continue
        if not sitemap_path(url):
            excluded_unsafe += 1
            continue
        blog = blog or "blog" in urlsplit(url).path.casefold()
        if (url, blog) in seen:
            continue
        if len(seen) >= 300:
            raise FetchError("failed", "Sitemap discovery limit exceeded")
        seen.add((url, blog))
        fetched = fetcher.fetch(url, allowed_path=sitemap_path)
        if fetched.response.code != 200:
            raise FetchError("failed", f"Sitemap HTTP {fetched.response.code}")
        data = fetched.response.body
        if data.startswith(b"\x1f\x8b"):
            with gzip.GzipFile(fileobj=BytesIO(data)) as compressed:
                data = compressed.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or b"<!DOCTYPE" in data.upper():
            raise FetchError("failed", "Sitemap exceeded XML safety limits")
        try:
            root = ET.fromstring(data)
        except ET.ParseError as error:
            raise FetchError("failed", "Sitemap did not contain valid XML") from error
        kind = node_name(root.tag)
        if kind not in ("sitemapindex", "urlset"):
            raise FetchError("failed", "Unexpected sitemap XML document")
        for item in root:
            if node_name(item.tag) not in ("sitemap", "url"):
                continue
            fields = {node_name(child.tag): (child.text or "").strip() for child in item}
            if not fields.get("loc"):
                continue
            location = urljoin(fetched.url, fields["loc"])
            if kind == "sitemapindex":
                pending.append((location, blog))
                continue
            try:
                page = fetcher.policy.clean(location)
            except UnsafeURL:
                excluded_unsafe += 1
                continue
            # Appearance in a product sitemap takes precedence over a blog-only listing.
            if page not in pages or not blog:
                lastmod = fields.get("lastmod", "")
                pages[page] = (lastmod if re.fullmatch(r"[0-9TtZz:.+\- ]{1,35}", lastmod) else "", blog)

    file.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    with file.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for url, (lastmod, blog) in sorted(pages.items()):
            prefix = "/" + urlsplit(url).path.strip("/").split("/")[0]
            classification = asdict(scope.classify(url, blog=blog))
            classification["out_of_scope"] = str(classification["out_of_scope"]).lower()
            writer.writerow({"url": url, "lastmod": lastmod, "path_prefix": prefix, **classification})
            counts[prefix] += 1
    return counts, excluded_unsafe
