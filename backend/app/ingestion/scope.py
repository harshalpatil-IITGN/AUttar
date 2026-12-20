"""URL policy and operator-editable crawl scope."""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlsplit, urlunsplit

import yaml

PUBLIC_AU_HOSTS = frozenset({"www.au.bank.in", "au.bank.in", "www.aubank.in", "offers.au.bank.in"})
AU_IMAGE_HOST = 'aemassets.au.bank.in'
DEFAULT_HOSTS = ",".join(sorted(PUBLIC_AU_HOSTS))
TRACKING = {"gclid", "fbclid", "msclkid", "dclid"}
PRIVATE_PATH = re.compile(
    r"(?i)(?:^|[/_-])(?:login|log-in|signin|sign-in|signup|register|registration|"
    r"apply|application|applications|onboarding|account-opening|netbanking|internet-banking|"
    r"internetbanking|mobile-banking|portal|customer-portal|session|otp|kyc|oauth|"
    r"authenticate|personal-banking-portal)(?:$|[/_.-])"
)


class UnsafeURL(ValueError):
    pass


@dataclass(frozen=True)
class URLPolicy:
    base_url: str
    allowed_hosts: frozenset[str]

    @classmethod
    def from_env(cls):
        hosts = frozenset(host.strip().lower() for host in
                          os.getenv("AUTTAR_ALLOWED_HOSTS", DEFAULT_HOSTS).split(",") if host.strip())
        # The newly approved public website and offers origin can also be
        # reached when an older deployment still has the original host list.
        hosts = hosts | {"au.bank.in", "offers.au.bank.in", AU_IMAGE_HOST}
        instance = cls(os.getenv("AUTTAR_BASE_URL", "https://www.au.bank.in"), hosts)
        base = instance.clean(instance.base_url)
        if urlsplit(base).path != "/":
            raise ValueError("AUTTAR_BASE_URL must be an approved HTTPS origin")
        return cls(base.rstrip("/"), hosts)

    def clean(self, url: str) -> str:
        try:
            parts = urlsplit(url)
            host = parts.hostname
            if (parts.scheme != "https" or host not in self.allowed_hosts
                    or parts.username is not None or parts.password is not None
                    or parts.port not in (None, 443)):
                raise UnsafeURL("URL is outside the approved HTTPS hosts")
        except ValueError as error:
            raise UnsafeURL("URL is outside the approved HTTPS hosts") from error
        path = unquote(parts.path or "/", errors="strict")
        if host == AU_IMAGE_HOST and path != '/robots.txt':
            # AU's AEM image service uses extensionless, named image renditions
            # and a fixed format query. It is an asset host, never a page source.
            if not re.fullmatch(r'/is/image/(?:aubank|aubankstage)/[A-Za-z0-9 _().:-]{1,220}', path):
                raise UnsafeURL('Image URL is outside the approved AU asset route')
            args = parse_qsl(parts.query, keep_blank_values=True)
            if len(args) > 1 or (args and (args[0][0] != 'fmt' or args[0][1] not in {'webp','png','jpg','jpeg'})):
                raise UnsafeURL('Unapproved AU image rendition parameters')
            return urlunsplit(('https', host, quote(path, safe='/:.-_()'), parts.query, ''))
        if (re.search(r"[%\\;@\x00-\x20\x7f]", path)
                or path.startswith("//") or any(part in (".", "..") for part in path.split("/"))
                or PRIVATE_PATH.search(path)):
            raise UnsafeURL("URL path is outside crawl policy")
        for name, _ in parse_qsl(parts.query, keep_blank_values=True):
            key = name.casefold()
            if not key.startswith("utm_") and key not in TRACKING:
                raise UnsafeURL("URL has a non-tracking query parameter")
        return urlunsplit(("https", host, quote(path, safe="/:@-._~!$&'()*+,;="), "", ""))

    def canonical(self, url: str, *, host: str) -> str:
        clean = urlsplit(self.clean(url))
        return self.clean(urlunsplit((clean.scheme, host, clean.path, "", "")))


@dataclass(frozen=True)
class Classification:
    product: str
    page_type: str
    tier: int
    out_of_scope: bool


class Scope:
    def __init__(self, config: dict, *, all_banking=False):
        self.all_banking = all_banking
        include = config["include"] + (config.get("banking_include", []) if all_banking else [])
        self.include = tuple(re.compile(pattern, re.I) for pattern in include)
        exclude = config["exclude"] + (config.get("banking_exclude", []) if all_banking else [])
        self.exclude = tuple(re.compile(pattern, re.I) for pattern in exclude)
        self.tiers = {int(tier): tuple(re.compile(pattern, re.I) for pattern in patterns)
                      for tier, patterns in config["tiers"].items()}
        self.page_limit = int(config["page_limit"])
        self.short_words = int(config["short_words"])
        self.include_blog = bool(config["include_blog"])
        self.banking_blog_include = tuple(
            re.compile(pattern, re.I)
            for pattern in (config.get("banking_blog_include", []) if all_banking else [])
        )
        if self.page_limit < 1 or self.short_words < 1 or set(self.tiers) != {1, 2}:
            raise ValueError("Crawl scope needs positive limits and tier 1 and 2 mappings")

    @classmethod
    def load(cls, path: Path, *, all_banking=False):
        return cls(yaml.safe_load(path.read_text(encoding="utf-8")), all_banking=all_banking)

    def classify(self, url: str, *, blog=False) -> Classification:
        if urlsplit(url).hostname == AU_IMAGE_HOST:
            return Classification('general', 'other', 3, True)
        path = unquote(urlsplit(url).path).casefold()
        blog = blog or bool(re.search(r"/blogs?(?:/|$)", path))
        words = path.replace("_", "-")
        if re.search(r"fixed[-/]?deposits?|(?:^|/)fd(?:/|$)", words):
            product = "fixed-deposit"
        elif "saving" in words:
            product = "savings"
        elif "deposit" in words:
            product = "deposits"
        else:
            product = "general"

        tier = next((tier for tier in (1, 2) if any(p.search(path) for p in self.tiers[tier])), 3)
        excluded = any(p.search(path) for p in self.exclude)
        offers = urlsplit(url).hostname == "offers.au.bank.in"
        public_offer = self.all_banking and offers and not re.search(
            r"(?:^|/)(?:claim|redeem|checkout|cart|profile|my-account|api|admin)(?:/|$)", path)
        public_pdf = self.all_banking and path.endswith('.pdf')
        out = excluded or not (public_offer or public_pdf or any(p.search(path) for p in self.include))
        if self.all_banking and path == "/" and not excluded:
            out = False
        if public_offer and not excluded:
            return Classification("general", "other", 2, False)
        if blog:
            if not excluded and any(p.fullmatch(path) for p in self.banking_blog_include):
                return Classification(product, "blog", 3, False)
            return Classification(product, "blog", 3, not self.include_blog or out)
        if re.search(r"faq|frequently-asked", path):
            page_type = "faq"
        elif re.search(r"charg|fees?|rates?", path):
            page_type = "fee"
        elif re.search(r"help|support|contact", path):
            page_type = "support"
        else:
            page_type = "product" if product != "general" else "other"
        return Classification(product, page_type, tier, out)
