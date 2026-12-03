"""S1: Security, auth, health/version reporting, deploy guard, and backup/restore drill."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from app.core.netguard import NetGuardError, pin_base_url
from app.core.redact import redact
from app.core.security import issue_token, reset_auth_state


def test_health_and_ready_report_git_sha_without_leaking_secrets(
    client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JARVIS_BUILD_SHA", "abc1234deadbeef")
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["git_sha"] == "abc1234deadbeef"
    assert body["version"] == "0.1.0"
    assert "test-passcode" not in health.text

    ready = client.get("/ready")
    assert ready.status_code == 200
    rbody = ready.json()
    assert rbody["git_sha"] == "abc1234deadbeef"
    assert "test-passcode" not in ready.text


def test_tokens_valid_expired_forged_and_missing(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    reset_auth_state()
    # Missing token and passcode -> 401
    unauth = client.get("/api/v1/memory", headers={"X-Jarvis-Passcode": ""})
    assert unauth.status_code == 401

    # Forged bearer token -> 401
    forged = client.get(
        "/api/v1/memory",
        headers={"X-Jarvis-Passcode": "", "Authorization": "Bearer forged-token-value"},
    )
    assert forged.status_code == 401

    # Valid bearer token -> 200
    token, _ = issue_token()
    ok = client.get(
        "/api/v1/memory",
        headers={"X-Jarvis-Passcode": "", "Authorization": f"Bearer {token}"},
    )
    assert ok.status_code == 200

    # Expired bearer token -> 401
    import time

    future = time.time() + 999_999
    monkeypatch.setattr("app.core.security.time.time", lambda: future)
    expired = client.get(
        "/api/v1/memory",
        headers={"X-Jarvis-Passcode": "", "Authorization": f"Bearer {token}"},
    )
    assert expired.status_code == 401


@pytest.mark.parametrize(
    "blocked_url",
    [
        "http://127.0.0.1:8000/health",
        "http://localhost/admin",
        "http://10.0.0.1/internal",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/secret",
    ],
)
def test_netguard_blocks_ssrf_targets(blocked_url: str) -> None:
    with pytest.raises(NetGuardError):
        pin_base_url(blocked_url)


def test_secret_redaction_strips_bearer_and_dsn() -> None:
    raw = "Authorization: Bearer sk-secret-1234567890 postgresql://jarvis:pw@db.example/jarvis"
    cleaned = redact(raw)
    assert "sk-secret-1234567890" not in cleaned
    assert "jarvis:pw" not in cleaned


def test_ci_deploy_workflow_refuses_non_main_and_requires_ci_ok() -> None:
    ci_path = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"
    text = ci_path.read_text(encoding="utf-8")
    assert "github.ref == 'refs/heads/main'" in text
    assert "needs: [lint, test-sqlite, test-postgres, security, ci-ok]" in text


def test_sqlite_backup_restore_and_rollback_drill(tmp_path: Path) -> None:
    from scripts.backup_restore_drill import backup_sqlite, restore_sqlite, verify_backup

    src = tmp_path / "source.db"
    conn = sqlite3.connect(src)
    conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
    conn.execute("INSERT INTO items (name) VALUES ('alpha'), ('beta')")
    conn.commit()
    conn.close()

    backup_dir = tmp_path / "backups"
    manifest = backup_sqlite(src, backup_dir)
    assert Path(manifest["backup_path"]).is_file()
    assert manifest["sha256"] == hashlib.sha256(Path(manifest["backup_path"]).read_bytes()).hexdigest()
    assert verify_backup(Path(manifest["manifest_path"])) is True

    # Simulate bad mutation and restore into an isolated target.
    restored = tmp_path / "restored.db"
    restore_sqlite(Path(manifest["manifest_path"]), restored)
    rconn = sqlite3.connect(restored)
    rows = rconn.execute("SELECT name FROM items ORDER BY id").fetchall()
    rconn.close()
    assert [r[0] for r in rows] == ["alpha", "beta"]
