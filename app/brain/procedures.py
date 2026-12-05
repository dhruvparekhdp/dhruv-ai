"""Reviewed procedures. A procedure never grants a capability.

Canonical owner of the `procedures` table. The foundations sprint store in
`app/procedures/registry.py` uses `procedure_registry` instead (D-058).
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from app.core.db import ddl_types, execute, execute_script, fetch_all, fetch_one, get_conn
from app.tools.registry import Risk, registry

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset({"the", "a", "an", "to", "for", "and", "of", "my", "me", "please"})


class ProcedureError(ValueError):
    """A procedure that is not reviewed or not well formed."""


def init_db() -> None:
    t = ddl_types()
    script = """
    CREATE TABLE IF NOT EXISTS procedures (
        procedure_id   TEXT PRIMARY KEY,
        name           TEXT NOT NULL,
        version        INTEGER NOT NULL,
        status         TEXT NOT NULL,
        summary        TEXT NOT NULL,
        preconditions  TEXT NOT NULL,
        inputs         TEXT NOT NULL,
        tool_allowlist TEXT NOT NULL,
        success        TEXT NOT NULL,
        reply          TEXT NOT NULL DEFAULT '',
        deterministic  INTEGER NOT NULL DEFAULT 0,
        source_mission_id TEXT NOT NULL DEFAULT '',
        supersedes     TEXT NOT NULL DEFAULT '',
        created_at     {ts} NOT NULL
    );
    """.format(**t)
    with get_conn() as conn:
        execute_script(conn, script)


def save(
    *,
    name: str,
    summary: str,
    preconditions: str = "",
    inputs: str = "",
    tool_allowlist: list[str] | None = None,
    success: str = "",
    reply: str = "",
    deterministic: bool = False,
    source_mission_id: str = "",
    status: str = "reviewed",
) -> dict[str, Any]:
    """Store a procedure only after a person has marked it reviewed."""
    if status != "reviewed":
        raise ProcedureError("only a reviewed procedure can be saved")
    title = name.strip()
    if not title:
        raise ProcedureError("name must not be empty")
    tools = [item.strip() for item in (tool_allowlist or []) if item.strip()]
    previous = _current_by_name(title)
    version = 1 if previous is None else int(previous["version"]) + 1
    procedure_id = f"proc_{uuid.uuid4().hex[:16]}"
    from datetime import UTC, datetime

    created = datetime.now(UTC).isoformat(timespec="microseconds")
    with get_conn() as conn:
        if previous is not None:
            execute(
                conn,
                "UPDATE procedures SET status = 'superseded' WHERE procedure_id = ?",
                (previous["procedure_id"],),
            )
        execute(
            conn,
            """
            INSERT INTO procedures (
                procedure_id, name, version, status, summary, preconditions, inputs,
                tool_allowlist, success, reply, deterministic, source_mission_id,
                supersedes, created_at
            ) VALUES (?, ?, ?, 'reviewed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                procedure_id, title, version, summary.strip(), preconditions.strip(),
                inputs.strip(), ",".join(tools), success.strip(), reply.strip(),
                1 if deterministic else 0, source_mission_id,
                "" if previous is None else previous["procedure_id"], created,
            ),
        )
    stored = get(procedure_id)
    if stored is None:
        raise ProcedureError("procedure was not stored")
    return stored


def list_procedures() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            """
            SELECT * FROM procedures WHERE status = 'reviewed'
            ORDER BY name, version DESC
            """,
        )
    return [_clean(row) for row in rows]


def get(procedure_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn, "SELECT * FROM procedures WHERE procedure_id = ?", (procedure_id,)
        )
    return _clean(row) if row else None


def match(prompt: str) -> list[dict[str, Any]]:
    """Rank reviewed procedures. A partial match says which words were missing."""
    wanted = _tokens(prompt)
    found: list[dict[str, Any]] = []
    for procedure in list_procedures():
        name_tokens = _tokens(procedure["name"] + " " + procedure["preconditions"])
        if not name_tokens:
            continue
        overlap = wanted & name_tokens
        if not overlap:
            continue
        missing = sorted(name_tokens - wanted)
        fit = "full" if not missing else "partial"
        found.append(
            {
                "procedure_id": procedure["procedure_id"],
                "name": procedure["name"],
                "version": procedure["version"],
                "fit": fit,
                "missing": missing,
                "reason": (
                    "The request covers this procedure."
                    if fit == "full"
                    else "Partial match. Missing: " + ", ".join(missing)
                ),
            }
        )
    found.sort(key=lambda item: (item["fit"] != "full", -len(item["reason"])))
    return found


def recheck(procedure_id: str) -> dict[str, Any]:
    """Re-read tool risk now. This does not run the tools."""
    procedure = get(procedure_id)
    if procedure is None or procedure["status"] != "reviewed":
        raise ProcedureError("unknown procedure")
    missing: list[str] = []
    needs_approval: list[str] = []
    allowed: list[str] = []
    for name in procedure["tool_allowlist"]:
        tool = registry.get(name)
        if tool is None:
            missing.append(name)
            continue
        if tool.risk is Risk.DANGEROUS:
            needs_approval.append(name)
            continue
        allowed.append(name)
    return {
        "procedure_id": procedure_id,
        "allowed": allowed,
        "missing": missing,
        "needs_approval": needs_approval,
        "executable": not missing and not needs_approval,
    }


def deterministic_reply(prompt: str) -> dict[str, Any] | None:
    """A full match with a fixed reply can answer without a model or a tool."""
    for hit in match(prompt):
        if hit["fit"] != "full":
            continue
        procedure = get(hit["procedure_id"])
        if procedure is None or not procedure["deterministic"] or not procedure["reply"]:
            continue
        check = recheck(procedure["procedure_id"])
        if check["missing"] or check["needs_approval"]:
            return None
        return {"procedure": procedure, "check": check}
    return None


def _current_by_name(name: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT * FROM procedures WHERE name = ? AND status = 'reviewed'
            ORDER BY version DESC LIMIT 1
            """,
            (name,),
        )
    return _clean(row) if row else None


def _tokens(text: str) -> set[str]:
    return {token for token in _TOKEN.findall(text.lower()) if token not in _STOP and len(token) > 2}


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(row)
    if cleaned.get("created_at") is not None:
        cleaned["created_at"] = str(cleaned["created_at"])
    raw = str(cleaned.get("tool_allowlist") or "")
    cleaned["tool_allowlist"] = [part for part in raw.split(",") if part]
    cleaned["deterministic"] = bool(cleaned.get("deterministic"))
    cleaned["version"] = int(cleaned.get("version") or 1)
    return cleaned
