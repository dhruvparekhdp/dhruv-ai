"""Seed a policy row for every tool without overwriting a row Dhruv already set."""

from __future__ import annotations

from app.core.db import ddl_types, execute, fetch_all, get_conn
from app.tools.registry import registry


def init_db() -> None:
    stamp = ddl_types()["ts"]
    with get_conn() as conn:
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS permission_policy (
                action TEXT PRIMARY KEY,
                level TEXT NOT NULL,
                updated_at {stamp} NOT NULL
            )"""
        )
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS permission_policy_versions (
                version_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                level TEXT NOT NULL,
                created_at {stamp} NOT NULL
            )"""
        )


def seed() -> int:
    """Insert a row for each registered tool that does not have one yet."""
    init_db()
    added = 0
    with get_conn() as conn:
        existing = {row["action"] for row in fetch_all(conn, "SELECT action FROM permission_policy")}
        for name in registry.names():
            if name in existing:
                continue
            tool = registry.get(name)
            level = tool.policy.value if tool is not None else "dangerous"
            execute(
                conn,
                "INSERT INTO permission_policy (action, level, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                (name, level),
            )
            added += 1
    return added


def drift() -> dict[str, list[str]]:
    """Tools with no row, and rows whose action is no longer a tool."""
    init_db()
    with get_conn() as conn:
        rows = {row["action"] for row in fetch_all(conn, "SELECT action FROM permission_policy")}
    names = set(registry.names())
    return {
        "missing_rows": sorted(names - rows),
        "orphan_rows": sorted(rows - names),
    }


def levels() -> dict[str, str]:
    init_db()
    with get_conn() as conn:
        rows = fetch_all(conn, "SELECT action, level FROM permission_policy")
    return {str(row["action"]): str(row["level"]) for row in rows}


def set_level(action: str, level: str) -> None:
    """A test helper for an existing row. Seeding must not call this."""
    init_db()
    with get_conn() as conn:
        execute(
            conn,
            "UPDATE permission_policy SET level = ?, updated_at = CURRENT_TIMESTAMP WHERE action = ?",
            (level, action),
        )
