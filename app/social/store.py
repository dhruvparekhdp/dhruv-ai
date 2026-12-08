"""Connected social accounts scoped by brand_id."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.db import execute, fetch_all, fetch_one, get_conn

_ALLOWED_PLATFORMS = frozenset({"instagram", "linkedin", "x"})


class SocialStoreError(ValueError):
    """Invalid account record."""


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS social_accounts (
                account_id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                handle TEXT NOT NULL,
                label TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (brand_id, platform, handle)
            )"""
        )


def _now() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat(timespec="seconds")


def _require_brand(brand_id: str) -> str:
    cleaned = str(brand_id or "").strip()
    if not cleaned:
        raise SocialStoreError("brand_id is required")
    return cleaned


def create_account(
    brand_id: str,
    *,
    platform: str,
    handle: str,
    label: str = "",
    account_id: str | None = None,
) -> dict[str, Any]:
    init_db()
    brand = _require_brand(brand_id)
    plat = str(platform or "").strip().lower()
    if plat not in _ALLOWED_PLATFORMS:
        raise SocialStoreError(f"platform must be one of {sorted(_ALLOWED_PLATFORMS)}")
    nick = str(handle or "").strip()
    if not nick:
        raise SocialStoreError("handle is required")
    record_id = account_id or f"soc_{uuid.uuid4().hex[:12]}"
    now = _now()
    with get_conn() as conn:
        execute(
            conn,
            """INSERT INTO social_accounts
               (account_id, brand_id, platform, handle, label, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (record_id, brand, plat, nick, str(label or ""), now, now),
        )
        row = fetch_one(conn, "SELECT * FROM social_accounts WHERE account_id = ?", (record_id,))
    assert row is not None
    return dict(row)


def get_account(brand_id: str, account_id: str) -> dict[str, Any] | None:
    init_db()
    brand = _require_brand(brand_id)
    with get_conn() as conn:
        row = fetch_one(
            conn,
            "SELECT * FROM social_accounts WHERE brand_id = ? AND account_id = ?",
            (brand, account_id),
        )
    return dict(row) if row else None


def list_accounts(brand_id: str) -> list[dict[str, Any]]:
    init_db()
    brand = _require_brand(brand_id)
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            "SELECT * FROM social_accounts WHERE brand_id = ? ORDER BY platform, handle",
            (brand,),
        )
    return [dict(row) for row in rows]


def delete_account(brand_id: str, account_id: str) -> bool:
    init_db()
    brand = _require_brand(brand_id)
    with get_conn() as conn:
        cur = execute(
            conn,
            "DELETE FROM social_accounts WHERE brand_id = ? AND account_id = ?",
            (brand, account_id),
        )
    return bool(getattr(cur, "rowcount", 0))