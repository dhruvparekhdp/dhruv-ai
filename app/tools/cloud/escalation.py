"""The chat escalation ladder: answer -> think deeper -> act -> ask for a skill.

`brain.escalate` and `missions.propose` are requests, not actions. Their
handlers do nothing but acknowledge; the chat orchestrator reads them from the
run's tool log after the turn and decides. A deeper model is one bounded
re-run, and a mission is dispatched by `MissionScheduler` like any other, so
the model never gains a way to call another agent or skip an approval.

These are offered to chat only, never listed in an agent YAML: inside a mission
there is nobody downstream to act on the request.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings
from app.core.db import fetch_one, get_conn
from app.core import usage as usage_ledger
from app.gaps import store as gap_store
from app.gaps.store import GapError
from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, ToolError, tool

CHAT_ONLY_TOOLS = (
    "brain.escalate",
    "missions.propose",
    "skills.request",
    "web.fetch",
    "web.search",
)

_DEEP_AGENT_ID = "deep-escalate"


def deep_escalation_block_reason() -> str | None:
    """Why brain.escalate must refuse, or None when a deep re-run is allowed."""
    settings = get_settings()
    if not settings.deep_model.strip():
        return (
            "Deep reasoning is not configured (set JARVIS_DEEP_MODEL to provider:model). "
            "Escalation was refused."
        )
    cap = settings.deep_daily_calls
    if cap <= 0:
        return "Deep escalation is disabled (JARVIS_DEEP_DAILY_CALLS is 0)."
    usage_ledger.init_db()
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT COUNT(*) AS n FROM llm_calls
            WHERE agent_id = ? AND substr(created_at, 1, 10) = ?
            """,
            (_DEEP_AGENT_ID, today),
        )
    count = int(row["n"]) if row else 0
    if count >= cap:
        return f"Deep escalation daily limit reached ({cap} calls)."
    return None


@tool(
    name="brain.escalate",
    description=(
        "Hand this question to a stronger reasoning model. Use only when the answer needs "
        "careful multi-step reasoning, analysis or planning you are not confident about. "
        "Not for questions that need a public page. Use web.search or web.fetch, "
        "which run in this chat."
    ),
    parameters={
        "type": "object",
        "properties": {"reason": {"type": "string", "description": "Why deeper reasoning is needed."}},
        "required": ["reason"],
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def brain_escalate_tool(**_: Any) -> str:
    blocked = deep_escalation_block_reason()
    if blocked:
        raise ToolError(blocked)
    return "Escalation accepted. Reply with one short line; a stronger model answers next."


@tool(
    name="missions.propose",
    description=(
        "Start a background mission for work chat cannot do: researching a person, company "
        "or event on the web, reading pages, multi-step tasks. The planner breaks it down; "
        "anything that leaves this machine waits for the user's approval. One per turn."
    ),
    parameters={
        "type": "object",
        "properties": {
            "goal": {"type": "string", "description": "The full, self-contained goal."},
            "why": {"type": "string", "description": "Why chat could not finish it."},
        },
        "required": ["goal"],
    },
    capability=Capability.WRITE,
    risk=Risk.SAFE,
    policy=PolicyLevel.INTERNAL_WRITE,
)
async def missions_propose_tool(goal: str, **_: Any) -> str:
    if not goal.strip():
        raise ToolError("goal is required")
    return (
        "Proposal recorded. Jarvis starts it after this reply. Tell the user briefly what "
        "will be done and that web access waits for their approval. Do not invent results."
    )


@tool(
    name="skills.request",
    description=(
        "File a missing skill for the next sprint when neither your tools, a deeper model, "
        "nor a mission could do what the user asked (for example: no integration exists "
        "for that service). Then tell the user it was filed."
    ),
    parameters={
        "type": "object",
        "properties": {
            "skill": {"type": "string", "description": "Short snake_case name, e.g. 'gmail_read'."},
            "need": {"type": "string", "description": "What the skill must be able to do."},
            "reason": {"type": "string", "description": "What blocked you today."},
            "example": {"type": "string", "description": "The user's request, verbatim."},
        },
        "required": ["skill", "need"],
    },
    capability=Capability.WRITE,
    risk=Risk.SAFE,
    policy=PolicyLevel.INTERNAL_WRITE,
)
async def skills_request_tool(
    skill: str, need: str, reason: str = "", example: str = "", **_: Any
) -> str:
    try:
        row = gap_store.record(skill, need=need, reason=reason, example=example)
    except GapError as exc:
        raise ToolError(str(exc)) from exc
    return f"Filed skill request '{row['skill']}' (asked {row['times_hit']} time(s))."
