"""Encyclopedic lookup from Wikipedia and Wikidata, without an approval (D-042).

Every other network tool parks for approval because the model chooses where
the request goes. Here it cannot: the hosts are constants below and the model
supplies only the topic text. Pages are read-only and nothing about the user is
sent except that topic.

For a person it also returns their current roles from Wikidata and what each
role is, so "who is X" can be answered as "X is the Prime Minister of India;
a Prime Minister is ...".

A miss or a doubtful match is said plainly. A private person usually has no
article, and the closest article is often somebody else with the same surname.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, ToolError, tool

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
WIKIPEDIA_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
TIMEOUT_SECONDS = 10
#: Wikimedia throttles generic agents; its policy asks for a contact URL.
USER_AGENT = "Jarvis/0.2 (https://github.com/dhruvparekhdp/dhruv-ai; personal assistant)"
MAX_ROLES = 3
_EXTRACT_CHARS = 1_200

#: Current positions (P39 with no end date) and occupations (P106). The QID is
#: validated before it is substituted, so this is not an injection point.
_ROLES_QUERY = """
SELECT ?roleLabel ?start ?kind WHERE {{
  {{ wd:{qid} p:P39 ?st . ?st ps:P39 ?role . BIND(1 AS ?kind)
     OPTIONAL {{ ?st pq:P580 ?start }} FILTER NOT EXISTS {{ ?st pq:P582 ?end }} }}
  UNION {{ wd:{qid} wdt:P106 ?role . BIND(2 AS ?kind) }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}} ORDER BY ?kind DESC(?start) LIMIT 10
"""

_QID = re.compile(r"^Q\d{1,12}$")
_WORD = re.compile(r"[a-z0-9]+")


async def _get_json(url: str, params: dict[str, str] | None = None) -> Any:
    from app.core.netguard import NetGuardError, request

    try:
        response = await request(
            "GET",
            url,
            params=params,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout_seconds=TIMEOUT_SECONDS,
        )
    except NetGuardError as exc:
        raise ToolError(str(exc)) from exc
    except Exception as exc:
        raise ToolError(f"Wikipedia/Wikidata unreachable: {type(exc).__name__}") from exc
    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise ToolError(f"Wikipedia/Wikidata returned HTTP {response.status_code}")
    return response.json()


async def _exact_title(topic: str) -> str | None:
    """The longest leading run of words (two or more) that is a real title.

    "Narendra Modi India" -> "Narendra Modi". Redirects are Wikipedia's own
    mapping, so "CEO" -> "Chief executive officer" is trusted. A single word is
    tried only when it is the whole topic: "Dhruv" alone is a given-name page,
    not the person asked about.
    """
    words = topic.split()
    floor = 1 if len(words) == 1 else 2
    candidates = [" ".join(words[:n]) for n in range(min(len(words), 6), floor - 1, -1)]
    if not candidates:
        return None
    data = await _get_json(WIKIPEDIA_API, {
        "action": "query", "titles": "|".join(candidates), "redirects": "1", "format": "json",
    })
    query = (data or {}).get("query") or {}
    resolved: dict[str, str] = {}
    for step in (query.get("normalized") or []) + (query.get("redirects") or []):
        resolved[step["from"]] = step["to"]
    existing = {
        page["title"] for page in (query.get("pages") or {}).values() if "missing" not in page
    }
    for candidate in candidates:
        title = candidate
        while title in resolved:
            title = resolved[title]
        if title in existing:
            return title
    return None


async def _search_title(topic: str) -> tuple[str | None, bool]:
    """(title, confident). Search ranking alone is not trusted: for "Narendra
    Modi India" the top hit is his wife's article."""
    exact = await _exact_title(topic)
    if exact:
        return exact, True
    data = await _get_json(WIKIPEDIA_API, {
        "action": "query", "list": "search", "srsearch": topic,
        "srlimit": "5", "format": "json",
    })
    titles = [str(h["title"]) for h in ((data or {}).get("query") or {}).get("search") or []]
    for title in titles:
        if _confident(topic, title):
            return title, True
    return (titles[0], False) if titles else (None, False)


async def _summary(title: str) -> dict[str, Any] | None:
    data = await _get_json(WIKIPEDIA_SUMMARY + quote(title.replace(" ", "_"), safe=""))
    if not isinstance(data, dict) or data.get("type") == "disambiguation":
        return None
    return data


async def _roles(qid: str) -> list[tuple[str, str]]:
    if not _QID.match(qid):
        return []
    data = await _get_json(WIKIDATA_SPARQL, {
        "query": _ROLES_QUERY.format(qid=qid), "format": "json",
    })
    roles: list[tuple[str, str]] = []
    seen: set[str] = set()
    for row in ((data or {}).get("results") or {}).get("bindings") or []:
        label = (row.get("roleLabel") or {}).get("value", "")
        # An unlabelled item comes back as its bare QID; it tells the user nothing.
        if not label or _QID.match(label) or label.lower() in seen:
            continue
        seen.add(label.lower())
        roles.append((label, (row.get("start") or {}).get("value", "")[:10]))
    return roles


def _confident(topic: str, title: str) -> bool:
    """Every significant word of the title appears in what was asked for."""
    asked = set(_WORD.findall(topic.lower()))
    title_words = [w for w in _WORD.findall(re.sub(r"\(.*?\)", "", title.lower())) if len(w) > 2]
    return bool(title_words) and all(w in asked for w in title_words)


def _page_url(summary: dict[str, Any]) -> str:
    return str(((summary.get("content_urls") or {}).get("desktop") or {}).get("page", ""))


def _clip(text: str) -> str:
    return text if len(text) <= _EXTRACT_CHARS else text[:_EXTRACT_CHARS].rsplit(" ", 1)[0] + " ..."


@tool(
    name="knowledge.lookup",
    description=(
        "Look up a well-known person, organisation, place or concept on Wikipedia, with the "
        "person's current roles from Wikidata and what each role means. Use for 'who is' / "
        "'what is' questions about public subjects. Pass the full name or term plus any "
        "disambiguating detail (e.g. 'Narendra Modi India'). Not for private individuals."
    ),
    parameters={
        "type": "object",
        "properties": {"topic": {"type": "string", "description": "Name or term to look up."}},
        "required": ["topic"],
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def knowledge_lookup_tool(topic: str, **_: Any) -> str:
    topic = " ".join(topic.split())[:200]
    if not topic:
        raise ToolError("topic is required")

    no_article = (
        f"Wikipedia has no article for '{topic}'. If this is a private person, "
        "public encyclopedias will not know them; propose a research mission instead."
    )
    title, confident = await _search_title(topic)
    if title and not confident:
        # The extract is withheld: given a paragraph, a model tends to present it.
        return (
            f"{no_article}\nThe closest article, '{title}', does not match the name asked "
            "about. If you meant that subject, look it up by its exact title."
        )
    summary = await _summary(title) if title else None
    if not title or not summary:
        return no_article

    lines = [
        f"{summary.get('title', title)} -- {summary.get('description', '')}".rstrip(" -"),
        _clip(str(summary.get("extract", ""))),
        f"Source: {_page_url(summary)}",
    ]

    qid = str(summary.get("wikibase_item", ""))
    try:
        roles = await _roles(qid) if qid else []
    except ToolError as exc:
        lines.append(f"(Current roles unavailable: {exc}.)")
        roles = []
    if roles:
        # Wikidata's newest position is often minor (a parliament seat); the
        # one Wikipedia leads with is the one worth explaining.
        lead = f"{summary.get('description', '')} {summary.get('extract', '')}".lower()
        roles.sort(key=lambda role: role[0].lower() not in lead)
        roles = roles[:6]
        lines.append("Current roles (Wikidata): " + "; ".join(
            f"{label} (since {start})" if start else label for label, start in roles
        ))
        for label, _start in roles[:MAX_ROLES]:
            role_summary = await _summary(label)
            if role_summary and role_summary.get("extract"):
                lines.append(
                    f"About the role '{label}': {_clip(str(role_summary['extract']))} "
                    f"Source: {_page_url(role_summary)}"
                )
    return "\n".join(lines)
