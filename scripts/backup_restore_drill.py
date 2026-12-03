"""Isolated SQLite backup, checksum verification, and restore drill.

Produces a consistent snapshot via sqlite3.backup(), records a SHA-256 manifest,
and restores into a disposable target so recovery can be tested without touching
production data.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_sqlite(source: Path, backup_dir: Path) -> dict[str, Any]:
    """Snapshot a SQLite database into backup_dir with a SHA-256 manifest."""
    if not source.is_file():
        raise FileNotFoundError(f"source database not found: {source}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"{source.stem}-{stamp}.db"
    manifest_path = backup_dir / f"{source.stem}-{stamp}.manifest.json"

    src_conn = sqlite3.connect(source)
    dst_conn = sqlite3.connect(backup_path)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    manifest: dict[str, Any] = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source_name": source.name,
        "backup_path": str(backup_path),
        "manifest_path": str(manifest_path),
        "size_bytes": backup_path.stat().st_size,
        "sha256": _sha256(backup_path),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_backup(manifest_path: Path) -> bool:
    """Return True only when the backup file exists, matches its SHA-256, and passes PRAGMA integrity_check."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    backup_path = Path(manifest["backup_path"])
    if not backup_path.is_file():
        return False
    if _sha256(backup_path) != manifest["sha256"]:
        return False
    conn = sqlite3.connect(backup_path)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
    finally:
        conn.close()
    return bool(row and row[0] == "ok")


def restore_sqlite(manifest_path: Path, target: Path) -> Path:
    """Verify the backup manifest and restore into target using sqlite3.backup()."""
    if not verify_backup(manifest_path):
        raise ValueError(f"backup verification failed for {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    backup_path = Path(manifest["backup_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(backup_path)
    dst_conn = sqlite3.connect(target)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return target
