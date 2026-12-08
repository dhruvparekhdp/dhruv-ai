"""Episode search over consolidated session summaries."""

from __future__ import annotations

import json
from typing import Any

from app.brain import episodes
from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, tool

init_db = episodes.init_db


@tool(
    name="episodes.search",
    description=(
        "Search past session episode summaries by keyword. Use when the user asks "
        "what you worked on recently or what happened in an earlier conversation."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Keywords to match in summaries."},
            "limit": {
                "type": "integer",
                "description": "Maximum episodes to return.",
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
async def episodes_search_tool(query: str, limit: int = 8, **_: Any) -> str:
    hits = episodes.search_episodes(query, limit=limit)
    if not hits:
        return f"No episodes match '{query}'."
    brief = [
        {
            "episode_id": item["episode_id"],
            "started_at": item.get("started_at"),
            "ended_at": item.get("ended_at"),
            "summary": item.get("summary"),
            "score": item.get("score"),
        }
        for item in hits
    ]
    return json.dumps(brief, ensure_ascii=False)