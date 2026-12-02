"""Agents the planner may name, with the capabilities each one actually has."""

from __future__ import annotations

from typing import Any

from app.agents.registry import PLANNER_AGENT_ID, registry


def capability_roster() -> list[dict[str, Any]]:
    """The planner is omitted. It does not assign work to itself."""
    rows: list[dict[str, Any]] = []
    for definition in registry.all():
        if definition.id == PLANNER_AGENT_ID:
            continue
        public = definition.describe()
        rows.append({"id": definition.id, "capabilities": public["capabilities"]})
    return rows
