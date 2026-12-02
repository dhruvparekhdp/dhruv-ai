"""HTTP watchers."""

from __future__ import annotations

import pytest

from app.watchers import store
from app.watchers.runner import run_watchers


@pytest.fixture
def watchers_db(env):
    store.init_db()
    return store


async def test_watcher_alerts_only_on_state_change(watchers_db, monkeypatch):
    store.upsert(name="svc", url="https://example.com/health", expect_status=200)
    store.set_state("svc", "up")

    class FakeResponse:
        status_code = 503

        def json(self):
            return {}

    async def fake_request(method: str, url: str, **kwargs: object) -> FakeResponse:
        del method, url, kwargs
        return FakeResponse()

    monkeypatch.setattr("app.watchers.runner.request", fake_request)

    first = await run_watchers()
    assert first["checked"] == 1
    assert any("DOWN" in a for a in first["alerts"])

    second = await run_watchers()
    assert second["alerts"] == []
