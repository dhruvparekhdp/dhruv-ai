"""Media assets: sha256 dedupe, files on disk, metadata in the system database."""

from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from typing import Any

from app.core.db import execute, fetch_one, get_conn


class MediaStoreError(ValueError):
    """Invalid upload or registration."""


def _media_root() -> Path:
    raw = os.getenv("JARVIS_MEDIA_ROOT", "").strip()
    if raw:
        root = Path(raw)
    else:
        from app.core.config import get_settings

        settings = get_settings()
        root = Path(settings.sqlite_path).resolve().parent / "media"
    root.mkdir(parents=True, exist_ok=True)
    return root


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS media_assets (
                asset_id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'image',
                rel_path TEXT NOT NULL,
                sha256 TEXT NOT NULL UNIQUE,
                mime TEXT NOT NULL DEFAULT 'application/octet-stream',
                bytes INTEGER NOT NULL DEFAULT 0,
                origin TEXT NOT NULL DEFAULT 'upload',
                created_at TEXT NOT NULL
            )"""
        )


def register_asset(
    brand_id: str,
    data: bytes,
    *,
    kind: str = "image",
    mime: str = "application/octet-stream",
    origin: str = "upload",
) -> dict[str, Any]:
    """Write bytes under the media root unless this sha256 already exists."""
    brand = (brand_id or "").strip()
    if not brand:
        raise MediaStoreError("brand_id is required")
    if not data:
        raise MediaStoreError("empty payload refused")
    init_db()
    digest = hashlib.sha256(data).hexdigest()
    with get_conn() as conn:
        existing = fetch_one(
            conn, "SELECT asset_id, brand_id, sha256, rel_path FROM media_assets WHERE sha256 = ?", (digest,)
        )
        if existing is not None:
            if existing["brand_id"] != brand:
                raise MediaStoreError("sha256 already registered for another brand")
            return {
                "asset_id": existing["asset_id"],
                "brand_id": existing["brand_id"],
                "sha256": existing["sha256"],
                "path": str(_media_root() / existing["rel_path"]),
                "deduped": True,
            }
        asset_id = f"med_{uuid.uuid4().hex[:16]}"
        rel_path = f"{brand}/{digest[:2]}/{digest}"
        dest = _media_root() / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        from datetime import UTC, datetime

        created_at = datetime.now(UTC).isoformat(timespec="microseconds")
        execute(
            conn,
            """INSERT INTO media_assets
               (asset_id, brand_id, kind, rel_path, sha256, mime, bytes, origin, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (asset_id, brand, kind, rel_path, digest, mime, len(data), origin, created_at),
        )
    return {
        "asset_id": asset_id,
        "brand_id": brand,
        "sha256": digest,
        "path": str(dest),
        "deduped": False,
    }


def get_asset(asset_id: str) -> dict[str, Any] | None:
    init_db()
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT * FROM media_assets WHERE asset_id = ?", (asset_id,))
    if row is None:
        return None
    return {
        "asset_id": row["asset_id"],
        "brand_id": row["brand_id"],
        "kind": row["kind"],
        "sha256": row["sha256"],
        "mime": row["mime"],
        "bytes": row["bytes"],
        "origin": row["origin"],
        "path": str(_media_root() / row["rel_path"]),
    }