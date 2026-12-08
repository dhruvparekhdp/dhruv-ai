"""Durable standing grants and the autonomy halt switch."""

from __future__ import annotations

import uuid
from typing import Any

from app.agency_autonomy.models import StandingGrant
from app.core.db import execute, fetch_all, fetch_one, get_conn

_HALT_ROW = "global"


def init_db() -> None:
    types = __import__("app.core.db", fromlist=["ddl_types"]).ddl_types()
    with get_conn() as conn:
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS standing_grants (
                grant_id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                action_class TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT {types["true"]},
                created_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS agency_autonomy_halt (
                id TEXT PRIMARY KEY,
                halted INTEGER NOT NULL DEFAULT {types["false"]},
                updated_at TEXT NOT NULL
            )"""
        )
        existing = fetch_one(conn, "SELECT id FROM agency_autonomy_halt WHERE id = ?", (_HALT_ROW,))
        if existing is None:
            from datetime import UTC, datetime

            now = datetime.now(UTC).isoformat(timespec="seconds")
            execute(
                conn,
                "INSERT INTO agency_autonomy_halt (id, halted, updated_at) VALUES (?, ?, ?)",
                (_HALT_ROW, 0, now),
            )


def _now() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat(timespec="seconds")


def is_halted() -> bool:
    init_db()
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT halted FROM agency_autonomy_halt WHERE id = ?", (_HALT_ROW,))
    if row is None:
        return False
    return bool(row["halted"])


def set_halt(halted: bool) -> dict[str, Any]:
    init_db()
    flag = 1 if halted else 0
    now = _now()
    with get_conn() as conn:
        execute(
            conn,
            "UPDATE agency_autonomy_halt SET halted = ?, updated_at = ? WHERE id = ?",
            (flag, now, _HALT_ROW),
        )
    return {"halted": halted, "updated_at": now}


def create_grant(
    brand_id: str,
    *,
    action_class: str,
    payload_hash: str,
    enabled: bool = True,
    grant_id: str | None = None,
) -> StandingGrant:
    init_db()
    record_id = grant_id or f"grt_{uuid.uuid4().hex[:12]}"
    now = _now()
    with get_conn() as conn:
        execute(
            conn,
            """INSERT INTO standing_grants
               (grant_id, brand_id, action_class, payload_hash, enabled, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (record_id, brand_id, action_class, payload_hash, 1 if enabled else 0, now),
        )
    return StandingGrant(
        grant_id=record_id,
        brand_id=brand_id,
        action_class=action_class,
        payload_hash=payload_hash,
        enabled=enabled,
        created_at=now,
    )


def find_grant(brand_id: str, action_class: str, payload_hash: str) -> StandingGrant | None:
    init_db()
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """SELECT * FROM standing_grants
               WHERE brand_id = ? AND action_class = ? AND payload_hash = ? AND enabled = 1""",
            (brand_id, action_class, payload_hash),
        )
    if row is None:
        return None
    return StandingGrant(
        grant_id=row["grant_id"],
        brand_id=row["brand_id"],
        action_class=row["action_class"],
        payload_hash=row["payload_hash"],
        enabled=bool(row["enabled"]),
        created_at=row["created_at"],
    )


def list_grants(brand_id: str) -> list[StandingGrant]:
    init_db()
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            "SELECT * FROM standing_grants WHERE brand_id = ? ORDER BY created_at DESC",
            (brand_id,),
        )
    return [
        StandingGrant(
            grant_id=row["grant_id"],
            brand_id=row["brand_id"],
            action_class=row["action_class"],
            payload_hash=row["payload_hash"],
            enabled=bool(row["enabled"]),
            created_at=row["created_at"],
        )
        for row in rows
    ]