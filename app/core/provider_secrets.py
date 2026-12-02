"""Encrypted provider-key storage for the authenticated settings UI."""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.db import add_column_if_missing, execute, fetch_all, get_conn

_ENV_PROVIDERS = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY"}
_SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
_lock = threading.RLock()


class KeyMissingError(Exception):
    """Stored provider rows exist, but the encryption key file does not."""


def key_path() -> Path:
    raw = (
        os.environ.get("JARVIS_SECRETS_KEY_PATH")
        or os.environ.get("JARVIS_SECRET_KEY_FILE")
        or "~/.jarvis/provider-keys.key"
    )
    return Path(raw).expanduser()


def key_state() -> str:
    """`ready`, `absent` (nothing to decrypt), or `unreadable` (rows without a key)."""
    path = key_path()
    if path.exists():
        return "ready"
    with get_conn() as conn:
        row = fetch_all(conn, "SELECT provider FROM provider_secrets LIMIT 1")
    return "unreadable" if row else "absent"


def _fernet() -> Fernet:
    path = key_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with _lock:
        if not path.exists():
            if key_state() == "unreadable":
                raise KeyMissingError("provider keys unreadable")
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "wb") as key_file:
                    key_file.write(Fernet.generate_key())
        os.chmod(path, 0o600)
        return Fernet(path.read_bytes())


def init_db() -> None:
    with get_conn() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS provider_secrets (
            provider TEXT PRIMARY KEY, encrypted_key TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1
        )""")
        for col, declaration in (("display_name", "TEXT NOT NULL DEFAULT ''"),
                                 ("endpoint", "TEXT NOT NULL DEFAULT ''"),
                                 ("model", "TEXT NOT NULL DEFAULT ''"),
                                 ("protocol", "TEXT NOT NULL DEFAULT 'openai'")):
            add_column_if_missing(conn, "provider_secrets", col, declaration)


def _rows() -> dict[str, dict[str, Any]]:
    with get_conn() as conn:
        return {row["provider"]: row for row in fetch_all(conn, "SELECT * FROM provider_secrets")}


def _decrypt(row: dict[str, Any]) -> str:
    try:
        return _fernet().decrypt(row["encrypted_key"].encode()).decode()
    except (InvalidToken, ValueError, KeyMissingError):
        return ""


def current_key(provider: str) -> str:
    row = _rows().get(provider)
    if row:
        return _decrypt(row) if row["enabled"] else ""
    env = _ENV_PROVIDERS.get(provider)
    return os.environ.get(env, "").strip() if env else ""


def status() -> dict[str, dict[str, Any]]:
    rows = _rows()
    result = {}
    for provider in sorted(set(rows) | set(_ENV_PROVIDERS)):
        row = rows.get(provider)
        key = _decrypt(row) if row else os.environ.get(_ENV_PROVIDERS.get(provider, ""), "").strip()
        result[provider] = {
            "provider": provider,
            "name": (row or {}).get("display_name") or provider.title(),
            "endpoint": (row or {}).get("endpoint", ""),
            "model": (row or {}).get("model", ""),
            "protocol": (row or {}).get("protocol", "openai"),
            "configured": bool(key),
            "enabled": bool(row["enabled"]) if row else bool(key),
            "source": "database" if row else ("environment" if key else "none"),
            "masked": "••••" + key[-4:] if key else "",
        }
    return result


def runtime_configs() -> list[dict[str, Any]]:
    """Enabled configured records suitable for an OpenAI-compatible endpoint."""
    return [
        {**row, "api_key": _decrypt(row)}
        for row in _rows().values()
        if row["enabled"] and row.get("endpoint") and row.get("model")
        and row.get("protocol") == "openai" and row["provider"] not in {"groq", "gemini"}
    ]


def reveal(provider: str) -> str:
    if not _SLUG.fullmatch(provider):
        raise ValueError("Invalid provider id.")
    row = _rows().get(provider)
    if row:
        return _decrypt(row)
    env = _ENV_PROVIDERS.get(provider)
    return os.environ.get(env, "").strip() if env else ""


def save(
    provider: str,
    key: str,
    *,
    name: str = "",
    endpoint: str = "",
    model: str = "",
    protocol: str = "openai",
) -> None:
    if not _SLUG.fullmatch(provider) or not key.strip() or len(key) > 4096:
        raise ValueError("Choose a provider and enter a valid API key.")
    if protocol not in {"openai", "gemini", "anthropic", "huggingface", "kaggle", "custom"}:
        raise ValueError("Choose a supported API format.")
    endpoint = endpoint.strip().rstrip("/")
    if endpoint:
        from app.core.netguard import NetGuardError, pin_base_url

        try:
            pin_base_url(endpoint)
        except NetGuardError as exc:
            raise ValueError(str(exc)) from exc
    encrypted = _fernet().encrypt(key.strip().encode()).decode()
    with get_conn() as conn:
        execute(conn, """INSERT INTO provider_secrets(
            provider, encrypted_key, enabled, display_name, endpoint, model, protocol
        )
            VALUES(?, ?, 1, ?, ?, ?, ?) ON CONFLICT(provider) DO UPDATE SET
            encrypted_key=excluded.encrypted_key, enabled=1, display_name=excluded.display_name,
            endpoint=excluded.endpoint, model=excluded.model, protocol=excluded.protocol""",
            (provider, encrypted, name.strip() or provider.title(), endpoint, model.strip(), protocol))


def clear(provider: str) -> None:
    if not _SLUG.fullmatch(provider):
        raise ValueError("Invalid provider id.")
    with get_conn() as conn:
        execute(conn, "DELETE FROM provider_secrets WHERE provider = ?", (provider,))


def set_enabled(provider: str, enabled: bool) -> None:
    if not _SLUG.fullmatch(provider):
        raise ValueError("Invalid provider id.")
    row = _rows().get(provider)
    if not row:
        env = _ENV_PROVIDERS.get(provider)
        key = os.environ.get(env, "").strip() if env else ""
        if not key:
            raise ValueError("Save an API key before enabling this provider.")
        cipher = _fernet().encrypt(key.encode()).decode()
        with get_conn() as conn:
            execute(conn, """INSERT INTO provider_secrets(provider, encrypted_key, enabled, display_name)
                VALUES(?, ?, ?, ?)""", (provider, cipher, int(enabled), provider.title()))
    else:
        with get_conn() as conn:
            execute(conn, "UPDATE provider_secrets SET enabled = ? WHERE provider = ?", (int(enabled), provider))
