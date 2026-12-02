"""Which search backend is configured. Snippets are not page reads."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit, urlunsplit


def choose_backend(*, searxng_url: str, search_api_key: str) -> str:
    """SearXNG when it is named, otherwise Tavily, otherwise none."""
    if searxng_url.strip():
        return "searxng"
    if search_api_key.strip():
        return "tavily"
    return "none"


def unavailable_message() -> str:
    return (
        "search unavailable (no SEARXNG_URL or SEARCH_API_KEY). "
        "Ask the user for a specific URL and use web.fetch instead."
    )


def canonical(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme.lower(), host, path, "", ""))


def dedupe(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the first result for each canonical URL."""
    seen: set[str] = set()
    kept: list[dict[str, Any]] = []
    for result in results:
        key = canonical(str(result.get("url") or ""))
        if not key or key in seen:
            continue
        seen.add(key)
        kept.append(result)
    return kept
