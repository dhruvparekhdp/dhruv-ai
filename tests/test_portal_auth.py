from __future__ import annotations

import pytest

from app.portal.auth import PortalTokenError, create_portal_token, parse_portal_token


def test_portal_token_round_trip():
    token = create_portal_token("cli_abc", ["read:reports", "read:drafts"], ttl_seconds=3600)
    parsed = parse_portal_token(token)
    assert parsed["client_id"] == "cli_abc"
    assert "read:drafts" in parsed["caps"]
    assert "read:reports" in parsed["caps"]


def test_portal_token_rejects_garbage():
    with pytest.raises(PortalTokenError):
        parse_portal_token("not-a-portal-token")