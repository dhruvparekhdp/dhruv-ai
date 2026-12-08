from __future__ import annotations

import pytest

from app.ads.base import AdsUnavailableError, fixture_adapter


def test_fixture_lists_campaigns_and_metrics():
    adapter = fixture_adapter()
    camps = adapter.list_campaigns("acct_demo")
    assert len(camps) >= 2
    metrics = adapter.metrics("acct_demo", camps[0]["campaign_id"])
    assert "impressions" in metrics


def test_unknown_account_is_unavailable():
    with pytest.raises(AdsUnavailableError):
        fixture_adapter().list_campaigns("missing")