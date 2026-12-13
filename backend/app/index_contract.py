"""Shared identity rules for contract fixtures and future store adapters."""

import hashlib
import re


def chunk_prefix(canonical_url: str) -> str:
    digest = hashlib.sha1(canonical_url.encode("utf-8"), usedforsecurity=False)
    return f"{digest.hexdigest()}#"


def index_name(model: str, dimension: int) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,62}", model) or dimension < 1:
        raise ValueError("Invalid embedding model slug or dimension")
    return f"auttar-{model}-{dimension}d"


def compatible_snapshot(candidate: dict, active: dict) -> bool:
    embedding = candidate["embedding"]
    return (
        candidate["index_name"] == index_name(embedding["model"], embedding["dimension"])
        and embedding == active["embedding"]
        and candidate["metric"] == active["metric"]
    )
