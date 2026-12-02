"""Skill requests: the sprint backlog Jarvis writes about itself.

When chat hits something no tool, mission or provider can do, the honest
answer is "I can't" -- but a bare refusal is lost the moment it is read. Each
gap is filed here so the next sprint is planned from what was actually asked.

One row per skill. A repeat bumps `times_hit` instead of adding a row, so the
backlog ranks itself by demand rather than filling with duplicates.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.db import ddl_types, execute, execute_script, fetch_all, fetch_one, get_conn

STATUSES = ("open", "planned", "done", "dismissed")
_TEXT_MAX = 500


class GapError(ValueError):
    """The request was malformed. The message is safe to return to the client."""


def init_db() -> None:
    t = ddl_types()
    script = """
    CREATE TABLE IF NOT EXISTS skill_requests (
        request_id  TEXT PRIMARY KEY,
        skill       TEXT NOT NULL UNIQUE,
        need        TEXT DEFAULT '',
        reason      TEXT DEFAULT '',
        example     TEXT DEFAULT '',
        status      TEXT DEFAULT 'open',
        times_hit   INTEGER DEFAULT 1,
        first_seen  {ts},
        last_seen   {ts}
    );
    """.format(**t)
    with get_conn() as conn:
        execute_script(conn, script)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _slug(skill: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", skill.strip().lower()).strip("_")
    if not slug or len(slug) > 64:
        raise GapError("skill must be a short name, e.g. 'person_lookup'")
    return slug


def record(skill: str, *, need: str, reason: str = "", example: str = "") -> dict[str, Any]:
    """File a gap, or count another hit on an existing open one."""
    slug = _slug(skill)
    now = _now()
    with get_conn() as conn:
        existing = fetch_one(conn, "SELECT * FROM skill_requests WHERE skill = ?", (slug,))
        if existing:
            execute(
                conn,
                "UPDATE skill_requests SET times_hit = times_hit + 1, last_seen = ?,"
                " example = ? WHERE skill = ?",
                (now, example[:_TEXT_MAX], slug),
            )
        else:
            execute(
                conn,
                "INSERT INTO skill_requests (request_id, skill, need, reason, example,"
                " status, times_hit, first_seen, last_seen) VALUES (?, ?, ?, ?, ?, 'open', 1, ?, ?)",
                (
                    f"gap_{uuid.uuid4().hex[:12]}", slug, need[:_TEXT_MAX],
                    reason[:_TEXT_MAX], example[:_TEXT_MAX], now, now,
                ),
            )
        row = fetch_one(conn, "SELECT * FROM skill_requests WHERE skill = ?", (slug,))
    if row is None:
        raise GapError(f"skill request '{slug}' was not stored")
    return _row(row)


def _row(raw: dict[str, Any]) -> dict[str, Any]:
    out = dict(raw)
    out["first_seen"] = str(out["first_seen"])
    out["last_seen"] = str(out["last_seen"])
    out["times_hit"] = int(out["times_hit"])
    return out


def list_requests(status: str = "") -> list[dict[str, Any]]:
    """Most-requested first."""
    if status and status not in STATUSES:
        raise GapError(f"status must be one of {list(STATUSES)}")
    sql = "SELECT * FROM skill_requests"
    params: tuple[Any, ...] = ()
    if status:
        sql += " WHERE status = ?"
        params = (status,)
    sql += " ORDER BY times_hit DESC, last_seen DESC"
    with get_conn() as conn:
        rows = fetch_all(conn, sql, params)
    return [_row(r) for r in rows]


def set_status(request_id: str, status: str) -> bool:
    if status not in STATUSES:
        raise GapError(f"status must be one of {list(STATUSES)}")
    with get_conn() as conn:
        found = fetch_one(conn, "SELECT request_id FROM skill_requests WHERE request_id = ?", (request_id,))
        if not found:
            return False
        execute(conn, "UPDATE skill_requests SET status = ? WHERE request_id = ?", (status, request_id))
    return True
