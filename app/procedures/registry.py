"""Reviewed procedures can be listed. Running one is a later scheduler ticket."""

from __future__ import annotations

import json
from typing import Any

from app.core.db import execute, fetch_all, get_conn
from app.procedures.schema import validate_procedure


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS procedures (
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
            """INSERT INTO procedures (procedure_id, version, body, executable)
               VALUES (?, ?, ?, 0)""",
            (checked["id"], checked["version"], json.dumps(checked)),
        )
    return checked


def listed() -> list[dict[str, Any]]:
    init_db()
    with get_conn() as conn:
        rows = fetch_all(conn, "SELECT body, executable FROM procedures")
    return [json.loads(row["body"]) | {"executable": bool(row["executable"])} for row in rows]
