"""Persistent, hashed Jarvis passcode storage.

The environment passcode is the bootstrap credential. After an authenticated
change, only a salted PBKDF2 verifier is persisted in the application database.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading

from app.core.db import execute, fetch_one, get_conn

_ITERATIONS = 600_000
_lock = threading.RLock()
_stored_verifier: str | None = None


def init_db() -> None:
    """Create the auth settings table and load its verifier into memory."""
    global _stored_verifier
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS auth_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )"""
        )
        row = fetch_one(
            conn,
            "SELECT setting_value FROM auth_settings WHERE setting_key = ?",
            ("passcode_verifier",),
        )
    with _lock:
        _stored_verifier = row["setting_value"] if row else None


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value.encode("ascii"))


def hash_passcode(passcode: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", passcode.encode("utf-8"), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${_encode(salt)}${_encode(digest)}"


def has_stored_passcode() -> bool:
    with _lock:
        return _stored_verifier is not None


def verify_passcode(passcode: str, verifier: str) -> bool:
    try:
        algorithm, rounds, salt, expected = verifier.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", passcode.encode("utf-8"), _decode(salt), int(rounds)
        )
        return hmac.compare_digest(digest, _decode(expected))
    except (ValueError, TypeError):
        return False


def matches(candidate: str, bootstrap_passcode: str) -> bool:
    with _lock:
        verifier = _stored_verifier
    if verifier is not None:
        return verify_passcode(candidate, verifier)
    return hmac.compare_digest(
        hashlib.sha256(bootstrap_passcode.encode("utf-8")).digest(),
        hashlib.sha256(candidate.encode("utf-8")).digest(),
    )


def set_passcode(passcode: str) -> None:
    """Persist the verifier before swapping the live process's auth value."""
    global _stored_verifier
    verifier = hash_passcode(passcode)
    with get_conn() as conn:
        execute(
            conn,
            """INSERT INTO auth_settings (setting_key, setting_value)
               VALUES (?, ?)
               ON CONFLICT(setting_key) DO UPDATE
               SET setting_value = excluded.setting_value""",
            ("passcode_verifier", verifier),
        )
    with _lock:
        _stored_verifier = verifier
