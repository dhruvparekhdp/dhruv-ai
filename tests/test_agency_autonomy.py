"""Sprint 55 autonomy grant scaffold."""

from __future__ import annotations

import pytest

from app.agency_autonomy.grants import execute_with_grant
from app.agency_autonomy.models import GrantRefusedError
from app.agency_autonomy import store


@pytest.fixture
def grants_db(env: object) -> None:
    del env
    store.init_db()
    store.set_halt(False)


def test_execute_refuses_when_halted(grants_db: None) -> None:
    store.set_halt(True)
    with pytest.raises(GrantRefusedError) as exc:
        execute_with_grant(brand_id="brd_x", action_class="publish_scheduled", payload_hash="abc")
    assert "halted" in str(exc.value).lower()


def test_execute_refuses_without_grant(grants_db: None) -> None:
    with pytest.raises(GrantRefusedError) as exc:
        execute_with_grant(brand_id="brd_x", action_class="reply_mention", payload_hash="hash1")
    assert "no standing grant" in str(exc.value).lower()


def test_execute_allows_matching_grant(grants_db: None) -> None:
    store.create_grant("brd_x", action_class="reply_mention", payload_hash="hash1")
    allowed = execute_with_grant(brand_id="brd_x", action_class="reply_mention", payload_hash="hash1")
    assert allowed["status"] == "allowed"
    assert allowed["action_class"] == "reply_mention"