"""Episodes.search tool and BM25 helper."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

import app.tools.cloud.episodes  # noqa: F401
from app.brain import episodes
from app.core.db import execute, get_conn
from app.tools.executor import execute_tool
from app.tools.registry import Capability


def _insert_episode(episode_id: str, summary: str) -> None:
    stamp = datetime.now(UTC).isoformat(timespec="microseconds")
    with get_conn() as conn:
        execute(
            conn,
            """
            INSERT INTO episodes (
                episode_id, source_kind, source_ref, source_ids, source_hash,
                started_at, ended_at, summary, confidence, status, source_count,
                supersedes, created_at
            ) VALUES (?, 'session', ?, 't1', ?, ?, ?, ?, 0.7, 'active', 1, '', ?)
            """,
            (episode_id, f"ref_{episode_id}", f"hash_{episode_id}", stamp, stamp, summary, stamp),
        )


@pytest.fixture
def episode_rows(agents: object) -> None:
    del agents
    episodes.init_db()
    _insert_episode("ep_monsoon", "planning a monsoon trip across the Western Ghats")
    _insert_episode("ep_pytest", "debugging pytest failures in the import pipeline")


def test_search_episodes_ranks_by_keyword(episode_rows: None) -> None:
    hits = episodes.search_episodes("monsoon trip", limit=5)
    assert hits
    assert hits[0]["episode_id"] == "ep_monsoon"
    assert hits[0]["score"] > 0


@pytest.mark.asyncio
async def test_episodes_search_tool(episode_rows: None) -> None:
    raw = await execute_tool(
        "episodes.search",
        {"query": "pytest"},
        granted_capabilities={Capability.READ},
        allowed_tools=["episodes.search"],
        mission_id="msn_ep",
        agent_id="assistant",
    )
    payload = json.loads(raw)
    assert payload
    assert payload[0]["episode_id"] == "ep_pytest"