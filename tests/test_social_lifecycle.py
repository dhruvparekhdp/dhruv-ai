from __future__ import annotations

from app.social.lifecycle import mark_expired, retract, revoke


def test_mark_expired_and_revoke():
    account = {"account_id": "acc_1", "auth": "connected", "credential_secret_ids": ["sec_1"]}
    expired = mark_expired(account)
    assert expired["auth"] == "expired"
    revoked = revoke(expired)
    assert revoked["auth"] == "revoked"
    assert revoked["credential_secret_ids"] == []


def test_retract_fixture_and_unavailable():
    assert retract("post_123", platform="fixture")["status"] == "retracted"
    live = retract("post_123", platform="linkedin")
    assert live["status"] == "unavailable"