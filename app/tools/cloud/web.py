"""Web tools.

Deliberately minimal: fetch a page and extract readable text. No search-engine
key is wired up because every free search API needs its own signup, and the
Research Agent is useful without one as long as it can read a URL you give it.

`web.search` is registered but returns an honest "not configured" message
rather than a fabricated result list -- a fake answer is worse than no answer.
"""

from __future__ import annotations

import html
import re
from typing import Any

from app.core.config import get_settings
from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, ToolError, tool

MAX_CHARS = 6_000
TIMEOUT_SECONDS = 15

_SCRIPT_STYLE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.DOTALL | re.IGNORECASE)
_TAGS = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\n{3,}")


def _to_text(raw_html: str) -> str:
    """Crude but dependency-free HTML → text."""
    text = _SCRIPT_STYLE.sub(" ", raw_html)
    text = _TAGS.sub(" ", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return _WHITESPACE.sub("\n\n", text).strip()


@tool(
    name="web.fetch",
    description=(
        "Fetch a web page and return its readable text. Use this to read a specific URL. "
        "Content is truncated, so prefer specific pages over site roots."
    ),
    parameters={
        "type": "object",
        "properties": {"url": {"type": "string", "description": "Absolute http(s) URL."}},
        "required": ["url"],
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    # Leaves the machine. The older SAFE label only means "no local mutation".
    policy=PolicyLevel.EXTERNAL,
)
async def web_fetch_tool(url: str, **_: Any) -> str:
    if not url.startswith(("http://", "https://")):
        raise ToolError("url must start with http:// or https://")

    from app.core.netguard import NetGuardError, request

    try:
        response = await request(
            "GET", url, headers={"User-Agent": "Jarvis/0.2 (personal assistant)"}, timeout_seconds=TIMEOUT_SECONDS
        )
    except NetGuardError as exc:
        raise ToolError(str(exc)) from exc
    except TimeoutError as exc:
        raise ToolError(f"timed out after {TIMEOUT_SECONDS}s fetching {url}") from exc
    except Exception as exc:
        raise ToolError(f"could not fetch {url}: {type(exc).__name__}") from exc

    if response.status_code >= 400:
        raise ToolError(f"{url} returned HTTP {response.status_code}")

    text = _to_text(response.text)
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n\n[truncated at {MAX_CHARS} characters]"
    return text or "[page had no extractable text]"


@tool(
    name="web.search",
    description="Search the web for a query. Returns result titles and URLs.",
    parameters={
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.EXTERNAL,
)
async def web_search_tool(query: str, **_: Any) -> str:
    import os

    from app.core.netguard import NetGuardError, request
    from app.tools.cloud.search_plan import choose_backend, unavailable_message

    settings = get_settings()
    backend = choose_backend(
        searxng_url=os.environ.get("SEARXNG_URL", ""),
        search_api_key=settings.search_api_key,
    )
    if backend == "none":
        # Honest failure. Inventing plausible-looking results would poison both
        # the answer and the training data collected from it.
        raise ToolError(unavailable_message())
    if backend == "searxng":
        raise ToolError("search unavailable (SearXNG is named and the host service is not up in this process)")

    try:
        response = await request(
            "POST",
            "https://api.tavily.com/search",
            json={"api_key": settings.search_api_key, "query": query, "max_results": 5},
            timeout_seconds=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        results = response.json().get("results", [])
    except NetGuardError as exc:
        raise ToolError(str(exc)) from exc
    except Exception as exc:
        raise ToolError(f"search failed: {type(exc).__name__}") from exc

    if not results:
        return f"No results for '{query}'."
    return "\n".join(
        f"- {item.get('title', 'untitled')} — {item.get('url', '')}\n  {item.get('content', '')[:300]}"
        for item in results
    )
