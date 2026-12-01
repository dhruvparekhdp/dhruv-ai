"""The morning brief is built from stored sections. A missing feed is named, not filled in."""

from __future__ import annotations

import json
from typing import Any

from app.core.db import execute, fetch_one, get_conn


def _section(name: str, content: Any) -> dict[str, Any]:
    if content is None or content == "":
        return {"name": name, "status": "unavailable"}
    return {"name": name, "status": "ok", "content": content}


def build(
    *,
    trading: Any = None,
    world: Any = None,
    today: Any = None,
    devices: Any = None,
    yesterday: Any = None,
    mood: Any = None,
) -> dict[str, Any]:
    """Assemble the brief. Numbers come from the caller. This function writes none."""
    sections = [
        _section("trading", trading),
        _section("world", world),
        _section("today", today),
        _section("devices", devices),
        _section("yesterday", yesterday),
        _section("mood", mood),
    ]
    return {"sections": sections}


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS brief_deliveries (
                brief_date TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def deliver(brief_date: str, brief: dict[str, Any]) -> dict[str, Any]:
    """Send at most one brief per date."""
    init_db()
    with get_conn() as conn:
        existing = fetch_one(conn, "SELECT brief_date FROM brief_deliveries WHERE brief_date = ?", (brief_date,))
        if existing is not None:
            return {"delivered": False, "brief_date": brief_date}
        execute(
            conn,
            "INSERT INTO brief_deliveries (brief_date, payload, created_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (brief_date, json.dumps(brief)),
        )
    return {"delivered": True, "brief_date": brief_date}
