"""Run enabled watchers; return alerts on state transitions."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from app.core.netguard import NetGuardError, request
from app.watchers import store

log = logging.getLogger("jarvis.watchers")

TIMEOUT = 15.0


def _due(watcher: dict[str, Any], now: datetime) -> bool:
    """A watcher runs only after its own interval, not on every scheduler tick."""
    last = store.last_checked_at(str(watcher["name"]))
    if not last:
        return True
    checked = datetime.fromisoformat(last)
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=UTC)
    return (now - checked).total_seconds() >= int(watcher.get("interval_seconds") or 0)


def _evaluate(body: dict[str, Any], path: str) -> bool:
    if not path:
        return True
    node: Any = body
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return bool(node)


async def check_one(watcher: dict[str, Any]) -> tuple[bool, int | None, str]:
    url = watcher["url"]
    expect = int(watcher["expect_status"])
    path = (watcher.get("expect_json_path") or "").strip()
    try:
        response = await request("GET", url, timeout_seconds=TIMEOUT)
    except (NetGuardError, Exception) as exc:  # noqa: BLE001 - a down watcher is a result
        return False, None, type(exc).__name__

    ok = response.status_code == expect
    detail = f"status={response.status_code}"
    if ok and path:
        try:
            payload = response.json()
        except json.JSONDecodeError:
            ok = False
            detail = "expected JSON body"
        else:
            ok = _evaluate(payload, path)
            if not ok:
                detail = f"json path {path!r} failed"
    return ok, response.status_code, detail


async def run_watchers() -> dict[str, Any]:
    alerts: list[str] = []
    checked = 0
    now = datetime.now(UTC)
    for watcher in store.list_watchers():
        if not watcher.get("enabled"):
            continue
        if not _due(watcher, now):
            continue
        checked += 1
        ok, status_code, detail = await check_one(watcher)
        name = watcher["name"]
        store.record_check(watcher_name=name, ok=ok, status_code=status_code, detail=detail)
        new_state = "up" if ok else "down"
        old_state = watcher.get("state") or "unknown"
        if old_state != new_state and old_state != "unknown":
            if new_state == "down":
                alerts.append(f"🔴 {name} is DOWN ({detail})")
            else:
                alerts.append(f"🟢 {name} is back UP")
        store.set_state(name, new_state)
    return {"status": "success", "checked": checked, "alerts": alerts}
