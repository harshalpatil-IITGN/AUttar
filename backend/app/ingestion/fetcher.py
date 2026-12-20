"""Sequential, robots-aware fetching with one transport seam for offline tests."""

import re
import time
from dataclasses import dataclass
from math import ceil
from typing import Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from .scope import UnsafeURL, URLPolicy

BOT = "AUttarBot"
BLOCKED_MESSAGE = "blocked_by_site: ask the organisers for allow-listing or a content export."
MAX_BYTES = 32 * 1024 * 1024
REDIRECTS = {301, 302, 303, 307, 308}
RETRYABLE = {408, 500, 502, 503, 504}
CHALLENGE = re.compile(
    rb"<title[^>]*>\s*(?:just a moment|access denied|attention required|verify (?:you|your))"
    rb"|id\s*=\s*['\"](?:challenge-form|cf-challenge)|/cdn-cgi/challenge-platform/"
    rb"|verify (?:that )?you are (?:a human|human)|captcha challenge",
    re.I,
)


@dataclass(frozen=True)
class Response:
    code: int
    headers: Mapping[str, str]
    body: bytes


@dataclass(frozen=True)
class Fetched:
    url: str
    response: Response


class FetchError(RuntimeError):
    def __init__(self, status: str, message: str, *, url: str | None = None):
        super().__init__(message)
        self.status = status
        self.url = url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        return None


def http_transport(url, headers, timeout):
    opener = build_opener(NoRedirect())
    try:
        response = opener.open(Request(url, headers=headers), timeout=timeout)
    except HTTPError as error:
        response = error
    with response:
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise FetchError("failed", "Response exceeded the size cap")
        return Response(response.code, {name.lower(): val for name, val in response.headers.items()}, data)


def is_challenge(response: Response) -> bool:
    return bool(CHALLENGE.search(response.body[:262144])) if not response.body.startswith(b"%PDF-") else False


class Fetcher:
    def __init__(self, policy: URLPolicy, contact: str, *, transport=http_transport,
                 now=time.monotonic, sleep=time.sleep):
        if not re.fullmatch(r"[^\s@()\x00-\x1f]+@[^\s@()\x00-\x1f]+\.[^\s@()\x00-\x1f]+", contact):
            raise ValueError("Set AUTTAR_CRAWL_CONTACT to a valid contact email before live commands")
        self.policy = policy
        self.user_agent = f"{BOT}/0.1 (hackathon prototype; contact: {contact})"
        self.transport, self.now, self.sleep = transport, now, sleep
        self.delay = 1.0
        self.last_request = None
        self.rules = {}
        self.blocked = False
        self.blocked_hosts = set()

    def _request(self, url: str, extra: dict) -> Response:
        host = urlsplit(url).hostname
        if self.blocked or host in self.blocked_hosts:
            raise FetchError("blocked_by_site", BLOCKED_MESSAGE, url=url)
        headers = {"User-Agent": self.user_agent, **extra}
        for attempt in range(3):
            if self.last_request is not None:
                self.sleep(max(0.0, self.last_request + self.delay - self.now()))
            self.last_request = self.now()
            try:
                reply = self.transport(url, headers, 15)
            except (OSError, URLError):
                if attempt == 2:
                    raise FetchError("failed", "Network request failed after retries") from None
            else:
                if (reply.code in (403, 429)
                        or (200 <= reply.code < 300 and (not reply.body.strip() or is_challenge(reply)))):
                    self.blocked_hosts.add(host)
                    if host in {urlsplit(self.policy.base_url).hostname, 'www.au.bank.in', 'au.bank.in'}:
                        self.blocked = True
                    raise FetchError("blocked_by_site", BLOCKED_MESSAGE, url=url)
                if reply.code not in RETRYABLE or attempt == 2:
                    return reply
            self.sleep(2 ** attempt)
        raise AssertionError("unreachable retry loop")

    def _chain(self, url: str, *, robots: bool, validators, allowed_path=None) -> Fetched:
        current = self.policy.clean(url)
        for _ in range(6):
            if allowed_path is not None and not allowed_path(current):
                raise UnsafeURL("Redirect left the permitted resource type")
            if robots and not self.robots_for(current).can_fetch(BOT, current):
                raise FetchError("blocked_by_robots", "Path disallowed by robots.txt")
            extra = validators(current) if callable(validators) else (validators if current == url else {})
            result = self._request(current, extra)
            if result.code not in REDIRECTS:
                return Fetched(current, result)
            location = result.headers.get("location")
            if not location:
                raise FetchError("failed", "Redirect has no Location header")
            current = self.policy.clean(urljoin(current, location))
            if not robots and urlsplit(current).path != "/robots.txt":
                raise UnsafeURL("robots.txt redirected outside its metadata path")
        raise FetchError("failed", "Redirect limit exceeded")

    def robots_for(self, url: str) -> RobotFileParser:
        host = urlsplit(url).hostname
        if host in self.rules:
            return self.rules[host]
        robots_url = f"https://{host}/robots.txt"
        fetched = self._chain(robots_url, robots=False, validators={})
        reply = fetched.response
        if reply.code not in (200, 404, 410):
            raise FetchError("failed", "Cannot read robots.txt")
        parser = RobotFileParser(robots_url)
        robots_text = reply.body.decode("utf-8-sig", errors="replace") if reply.code == 200 else ""
        # RobotFileParser expects whole seconds. Round a fractional directive up.
        robots_text = re.sub(
            r"(?im)^(\s*crawl-delay\s*:\s*)(\d+\.\d+)(?=\s*(?:#|$))",
            lambda match: match[1] + str(ceil(float(match[2]))), robots_text,
        )
        parser.parse(robots_text.splitlines())
        delay = parser.crawl_delay(BOT)
        if delay is not None:
            self.delay = max(self.delay, delay)
        self.rules[host] = parser
        self.rules.setdefault(urlsplit(fetched.url).hostname, parser)
        return parser

    def fetch(self, url: str, *, validators=None, allowed_path=None) -> Fetched:
        return self._chain(self.policy.clean(url), robots=True, validators=validators or {},
                           allowed_path=allowed_path)
