"""Reviewed procedures can be listed. Running one is a later scheduler ticket.

Canonical runtime procedures live in `app/brain/procedures.py` (`procedures`
table). This registry is the foundations sprint store and uses
`procedure_registry` so the two schemas do not collide (D-058).
"""

from __future__ import annotations

import json
from typing import Any

from app.core.db import execute, fetch_all, fetch_one, get_conn, is_postgres
from app.procedures.schema import validate_procedure

_TABLE = "procedure_registry"


def _table_exists(conn: Any, name: str) -> bool:
    if is_postgres():
        row = fetch_one(
            conn,
            "SELECT 1 AS ok FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = ?",
            (name,),
        )
        return row is not None
    row = fetch_one(
        conn,
        "SELECT 1 AS ok FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    )
    return row is not None


def _has_column(conn: Any, table: str, column: str) -> bool:
    if is_postgres():
        row = fetch_one(
            conn,
            "SELECT 1 AS ok FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = ? AND column_name = ?",
            (table, column),
        )
        return row is not None
    rows = fetch_all(conn, f"PRAGMA table_info({table})")
    return any(str(row["name"]) == column for row in rows)


def init_db() -> None:
    with get_conn() as conn:
        # Registry rows carry a JSON `body` column; brain procedures do not.
        if (
            not _table_exists(conn, _TABLE)
            and _table_exists(conn, "procedures")
            and _has_column(conn, "procedures", "body")
            and not _has_column(conn, "procedures", "name")
        ):
            conn.execute("ALTER TABLE procedures RENAME TO procedure_registry")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS procedure_registry (
                procedure_id TEXT NOT NULL,
                version TEXT NOT NULL,
                body TEXT NOT NULL,
                executable INTEGER NOT NULL,
                PRIMARY KEY (procedure_id, version)
            )"""
        )


def save(raw: dict[str, Any]) -> dict[str, Any]:
    checked = validate_procedure(raw)
    init_db()
    with get_conn() as conn:
        execute(
            conn,
            """INSERT INTO procedure_registry (procedure_id, version, body, executable)
               VALUES (?, ?, ?, 0)""",
            (checked["id"], checked["version"], json.dumps(checked)),
        )
    return checked


def listed() -> list[dict[str, Any]]:
    init_db()
    with get_conn() as conn:
        rows = fetch_all(conn, "SELECT body, executable FROM procedure_registry")
    return [json.loads(row["body"]) | {"executable": bool(row["executable"])} for row in rows]
