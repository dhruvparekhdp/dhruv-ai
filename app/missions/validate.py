"""Refuse a plan that cannot be run. A broken graph never reaches an agent."""

from __future__ import annotations

from typing import Any


def validate_plan(
    tasks: list[dict[str, Any]],
    *,
    max_tasks: int,
    max_depth: int,
    agents: set[str],
) -> list[str]:
    """Return the reasons a plan must not be dispatched. Empty means it may run."""
    reasons: list[str] = []
    if len(tasks) > max_tasks:
        reasons.append(f"{len(tasks)} tasks exceeds max_tasks {max_tasks}")
    ids = [str(task.get("id") or "") for task in tasks]
    if any(not task_id for task_id in ids) or len(ids) != len(set(ids)):
        reasons.append("task ids must be present and unique")
    known = set(ids)
    graph: dict[str, list[str]] = {}
    for task in tasks:
        agent = str(task.get("agent") or "")
        if agent not in agents:
            reasons.append(f"unknown agent {agent or '(blank)'}")
        depth = int(task.get("depth") or 0)
        if depth > max_depth:
            reasons.append(f"task {task.get('id')} depth {depth} exceeds max_depth {max_depth}")
        deps = [str(item) for item in (task.get("depends_on") or [])]
        missing = [item for item in deps if item not in known]
        if missing:
            reasons.append(f"task {task.get('id')} depends on a missing task")
        graph[str(task.get("id"))] = deps
    if _cyclic(graph):
        reasons.append("the plan has a cycle")
    return reasons


def _cyclic(graph: dict[str, list[str]]) -> bool:
    visiting: set[str] = set()
    visited: set[str] = set()

    def walk(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for dep in graph.get(node, []):
            if walk(dep):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    return any(walk(node) for node in graph)
