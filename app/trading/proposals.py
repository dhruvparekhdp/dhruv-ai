"""A proposal is a request. It does not place an order."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.db import ddl_types, execute, fetch_one, get_conn


class LiveRefusedError(RuntimeError):
    """Live trading is closed until the owner runs the go-live ceremony."""


class ExecuteRefusedError(RuntimeError):
    """Placing the order is the engine repository, not this process."""


def live_trading_open() -> bool:
    """Live orders stay closed. The ceremony that opens them is an owner act."""
    return False


def init_db() -> None:
    stamp = ddl_types()["ts"]
    with get_conn() as conn:
        conn.execute(
            f"""CREATE TABLE IF NOT EXISTS trade_proposals (
                proposal_id TEXT PRIMARY KEY,
                engine TEXT NOT NULL,
                book TEXT NOT NULL,
                instrument TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at {stamp} NOT NULL
            )"""
        )


def create(raw: dict[str, Any]) -> dict[str, str]:
    """Store a paper proposal. A live book is refused before any row is written."""
    book = str(raw.get("book") or "")
    if book == "live" and not live_trading_open():
        raise LiveRefusedError("live trading is closed")
    if book != "paper":
        raise LiveRefusedError("only a paper proposal can be stored")
    init_db()
    proposal_id = f"prop_{uuid.uuid4().hex[:16]}"
    with get_conn() as conn:
        execute(
            conn,
            """INSERT INTO trade_proposals
               (proposal_id, engine, book, instrument, side, quantity, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'proposed', CURRENT_TIMESTAMP)""",
            (
                proposal_id,
                str(raw.get("engine") or ""),
                book,
                str(raw.get("instrument") or ""),
                str(raw.get("side") or ""),
                str(raw.get("quantity") or ""),
            ),
        )
        row = fetch_one(conn, "SELECT status FROM trade_proposals WHERE proposal_id = ?", (proposal_id,))
    if row is None:
        raise LiveRefusedError("the proposal was not stored")
    return {"proposal_id": proposal_id, "status": str(row["status"])}


def approve(proposal_id: str) -> dict[str, str]:
    """Mark a paper proposal approved. Approval still does not place an order."""
    init_db()
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT status, book FROM trade_proposals WHERE proposal_id = ?", (proposal_id,))
        if row is None or row["status"] != "proposed" or row["book"] != "paper":
            raise LiveRefusedError("only a proposed paper trade can be approved")
        execute(conn, "UPDATE trade_proposals SET status = 'approved' WHERE proposal_id = ?", (proposal_id,))
    return {"proposal_id": proposal_id, "status": "approved"}


def execute_proposal(proposal_id: str) -> None:
    """The engine execute route is not in this repository."""
    del proposal_id
    raise ExecuteRefusedError("paper execution stays in the engine repository")
