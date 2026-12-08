"""Ads adapter contract and fixture implementation."""

from __future__ import annotations

from typing import Any, Protocol


class AdsUnavailableError(RuntimeError):
    """Honest refusal when ads are not configured."""


class AdsAdapter(Protocol):
    def list_campaigns(self, account_id: str) -> list[dict[str, Any]]: ...

    def metrics(self, account_id: str, campaign_id: str) -> dict[str, Any]: ...


class FixtureAdsAdapter:
    """In-memory campaigns for tests — no network."""

    def __init__(self) -> None:
        self._campaigns: dict[str, list[dict[str, Any]]] = {
            "acct_demo": [
                {"campaign_id": "camp_1", "name": "Awareness", "status": "active"},
                {"campaign_id": "camp_2", "name": "Retarget", "status": "paused"},
            ]
        }
        self._metrics: dict[str, dict[str, Any]] = {
            "camp_1": {"impressions": 1200, "clicks": 48, "spend_cents": 3500},
            "camp_2": {"impressions": 0, "clicks": 0, "spend_cents": 0},
        }

    def list_campaigns(self, account_id: str) -> list[dict[str, Any]]:
        if account_id not in self._campaigns:
            raise AdsUnavailableError(f"no fixture data for account {account_id}")
        return list(self._campaigns[account_id])

    def metrics(self, account_id: str, campaign_id: str) -> dict[str, Any]:
        del account_id
        if campaign_id not in self._metrics:
            raise AdsUnavailableError(f"unknown campaign {campaign_id}")
        return dict(self._metrics[campaign_id])


def fixture_adapter() -> FixtureAdsAdapter:
    return FixtureAdsAdapter()