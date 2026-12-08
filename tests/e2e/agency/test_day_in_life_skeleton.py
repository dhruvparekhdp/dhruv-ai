"""Skeleton day-in-the-life wiring — full golden sim is Sprint 70 production."""

from __future__ import annotations

import pytest

fixture_publish = pytest.importorskip("app.social.fixture_publish")
autonomy_halt = pytest.importorskip("app.agency_autonomy.halt")


def test_fixture_publish_respects_halt(env):
    autonomy_halt.resume_all()
    result = fixture_publish.fixture_publish(
        brand_id="brand_e2e",
        account_id="acc_fixture",
        body="Hello from the harness",
        item_id="item_1",
    )
    assert result["status"] == "published"
    assert result["url"].startswith("https://fixture.example/")
    autonomy_halt.halt_brand("brand_e2e")
    with pytest.raises(fixture_publish.PublishRefusedError):
        fixture_publish.fixture_publish(
            brand_id="brand_e2e",
            account_id="acc_fixture",
            body="Should not ship",
        )