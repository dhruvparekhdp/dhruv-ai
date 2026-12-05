"""Sprint 20 regressions: network guard, scopes, logs, uploads, depth, watchers."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import httpx
import pytest

from app.core.netguard import NetGuardError, request
from app.core.redact import redact
from app.memory import search as memory_search
from app.memory import store
from app.missions import store as mission_store
from app.missions.models import Budget, Mission, Task
from app.missions.scheduler import MissionScheduler
from app.tools.cloud.memory import resolve_scopes
from app.tools.cloud.ocr import upload_file
from app.tools.registry import ToolError, registry


def _run(coro: object) -> httpx.Response:
    return asyncio.run(coro)  # type: ignore[arg-type]


def test_guard_blocks_private_redirects_and_pins_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    def public(host: str, port: int) -> list[str]:
        return ["8.8.8.8"]

    def handler(incoming: httpx.Request) -> httpx.Response:
        if incoming.url.host == "127.0.0.1":
            return httpx.Response(200, text="should not be fetched")
        if incoming.url.path == "/go":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/secret"})
        assert incoming.url.host == "8.8.8.8"
        return httpx.Response(200, text="ok")

    transport = httpx.MockTransport(handler)
    with pytest.raises(NetGuardError):
        _run(request("GET", "http://10.1.2.3/x", transport=transport, resolver=public))
    with pytest.raises(NetGuardError):
        _run(request("GET", "http://public.test/go", transport=transport, resolver=public))

    rebound = {"n": 0}

    def rebind(host: str, port: int) -> list[str]:
        rebound["n"] += 1
        return ["8.8.8.8"] if rebound["n"] == 1 else ["127.0.0.1"]

    body = _run(request("GET", "http://rebind.test/page", transport=transport, resolver=rebind))
    assert body.text == "ok"
    assert rebound["n"] == 1

    monkeypatch.setenv("JARVIS_NET_ALLOW", "100.64.1.5:11434")

    def allowed(host: str, port: int) -> list[str]:
        raise AssertionError(host)

    def allow_handler(incoming: httpx.Request) -> httpx.Response:
        assert incoming.url.host == "100.64.1.5"
        return httpx.Response(200, text="local")

    allowed_body = _run(
        request(
            "GET",
            "http://100.64.1.5:11434/api",
            transport=httpx.MockTransport(allow_handler),
            resolver=allowed,
        )
    )
    assert allowed_body.text == "local"


def test_http_clients_stay_inside_the_guard() -> None:
    allowed = {Path("app/core/netguard.py"), Path("app/adapters/client.py")}
    for path in Path("app").rglob("*.py"):
        if path in allowed or "dhruv-ai" in path.parts:
            continue
        assert "httpx.AsyncClient(" not in path.read_text(encoding="utf-8"), str(path)


def test_logs_drop_tokens_and_httpx_is_quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.structured_log import configure_logging

    configure_logging()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert "AAHsecretvalue" not in redact("calling bot123456:AAHsecretvalue")
    assert "s3cret" not in redact("postgresql://jarvis:s3cret@localhost/db")
    assert "abcdefghij" not in redact("Authorization: Bearer abcdefghij")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_live_secret_value")
    assert "gsk_live_secret_value" not in redact("provider said gsk_live_secret_value")


def test_omitted_scope_hides_mission_scratch(agents: object) -> None:
    store.write("user", "city", "Pune")
    store.write("mission", "scratch", "mission only secret", scope_key="msn_a")
    found = memory_search.search("secret")
    assert all(row["scope"] != "mission" for row in found["results"])
    chat = resolve_scopes("", "", ["mission"])
    assert ("mission", "msn_a") not in chat
    assert resolve_scopes("", "msn_a", ["mission"]) == [("mission", "msn_a")]
    with pytest.raises(store.MemoryError_):
        resolve_scopes("mission", "", ["user", "project"])


def test_upload_jail_refuses_escape(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "uploads"
    root.mkdir()
    monkeypatch.setenv("JARVIS_UPLOAD_DIR", str(root))
    outside = tmp_path / "passwd"
    outside.write_text("nope", encoding="utf-8")
    (root / "ok.txt").write_text("yes", encoding="utf-8")
    (root / "escape").symlink_to(outside)
    assert upload_file(str(root / "ok.txt")).read_text(encoding="utf-8") == "yes"
    with pytest.raises(ToolError):
        upload_file(str(root / "escape"))
    with pytest.raises(ToolError):
        upload_file(str(outside))
    with pytest.raises(ToolError):
        upload_file(str(root / ".." / "passwd"))


def test_missing_key_is_not_regenerated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agents: object) -> None:
    from app.core import provider_secrets

    key = tmp_path / "vault.key"
    monkeypatch.setenv("JARVIS_SECRETS_KEY_PATH", str(key))
    provider_secrets.init_db()
    provider_secrets.save("groq", "gsk_test_key_value_1234")
    key.unlink()
    assert provider_secrets.key_state() == "unreadable"
    with pytest.raises(provider_secrets.KeyMissingError):
        provider_secrets._fernet()
    assert not key.exists()


def test_follow_up_stops_at_max_depth(agents: object) -> None:
    mission = Mission(mission_id="msn_depth", goal="go", budget=Budget(max_depth=3))
    mission_store.create_mission(mission)
    parent = Task(
        task_id="task_parent",
        mission_id=mission.mission_id,
        agent_id="assistant",
        objective="parent",
        depth=3,
    )
    mission_store.create_tasks([parent])
    assert MissionScheduler().admit_follow_up(
        mission, parent, agent_id="assistant", objective="deeper"
    ) == ""
    messages = mission_store.list_messages(mission.mission_id)
    assert any(item["action"] == "task.refused" for item in messages)


def test_watcher_waits_for_its_interval(agents: object, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.watchers import runner
    from app.watchers import store as watcher_store

    watcher_store.init_db()
    watcher_store.upsert(name="probe", url="https://example.com/health", interval_seconds=3600)
    calls = {"n": 0}

    async def fake_check(_watcher: dict[str, object]) -> tuple[bool, int | None, str]:
        calls["n"] += 1
        return True, 200, "ok"

    monkeypatch.setattr(runner, "check_one", fake_check)
    first = asyncio.run(runner.run_watchers())
    second = asyncio.run(runner.run_watchers())
    assert first["checked"] == 1
    assert second["checked"] == 0
    assert calls["n"] == 1


def test_permission_matrix_lists_every_tool() -> None:
    import app.tools.cloud
    import app.tools.node

    assert app.tools.cloud
    assert app.tools.node
    text = Path("docs/architecture/permission-matrix.md").read_text(encoding="utf-8")
    for name in registry.names():
        assert f"`{name}`" in text


def test_netguard_validates_nat64_embedded_ipv4() -> None:
    from app.core.netguard import NetGuardError, Resolver, pin_base_url

    def _fixed(ip: str) -> Resolver:
        def _resolve(_host: str, _port: int) -> list[str]:
            return [ip]

        return _resolve

    pinned = pin_base_url("https://dhruvparekh.in", resolver=_fixed("64:ff9b::344a:66d"))
    assert pinned.sni_hostname == "dhruvparekh.in"
    for private_nat64 in ("64:ff9b::7f00:1", "64:ff9b::a9fe:a9fe", "64:ff9b::0a00:0001"):
        with pytest.raises(NetGuardError):
            pin_base_url("https://dhruvparekh.in", resolver=_fixed(private_nat64))
