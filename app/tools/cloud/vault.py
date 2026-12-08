"""Vault document search (derived index over Markdown notes)."""

from __future__ import annotations

import json
from typing import Any

from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, ToolError, tool
from app.vault import store

init_db = store.init_db


@tool(
    name="vault.search",
    description=(
        "Search notes in the knowledge vault by substring in title, path, or body. "
        "Use for personal reference material stored as Markdown."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Substring to match (case-insensitive)."},
            "limit": {
                "type": "integer",
                "description": "Maximum documents to return.",
                "minimum": 1,
                "maximum": 50,
            },
        },
        "required": ["query"],
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def vault_search_tool(query: str, limit: int = 20, **_: Any) -> str:
    try:
        hits = store.search(query, limit=limit)
    except store.VaultError as exc:
        raise ToolError(str(exc)) from exc
    if not hits:
        return f"No vault documents match '{query}'."
    brief = [
        {
            "doc_id": item["doc_id"],
            "path": item["path"],
            "title": item.get("title") or "",
            "snippet": (item.get("body_text") or "")[:240],
        }
        for item in hits
    ]
    return json.dumps(brief, ensure_ascii=False)