"""Sprint 52 mail fixture scaffolding."""

from __future__ import annotations

import json

import pytest

import app.tools.cloud.mail  # noqa: F401
from app.mail.fixture import get_fixture_mailbox, reset_fixture, sent_messages
from app.missions.models import ApprovalDecision
from app.missions import store as mission_store
from app.tools.executor import execute_tool
from app.tools.registry import Capability


@pytest.fixture
def mail_fixture(env: object, monkeypatch: pytest.MonkeyPatch) -> None:
    del env
    monkeypatch.setenv("JARVIS_MAIL_FIXTURE", "1")
    mission_store.init_db()
    reset_fixture()


async def _mail(tool: str, arguments: dict, *, approval_id: str | None = None) -> str:
    return await execute_tool(
        tool,
        arguments,
        granted_capabilities={Capability.READ, Capability.WRITE},
        allowed_tools=["mail.search", "mail.read", "mail.draft", "mail.send"],
        mission_id="msn_mail",
        agent_id="marketing",
        approval_id=approval_id,
    )


@pytest.mark.asyncio
async def test_search_and_read_fixture_mail(mail_fixture: None) -> None:
    listing = json.loads(await _mail("mail.search", {"query": "launch"}))
    assert len(listing["messages"]) == 1
    body = json.loads(await _mail("mail.read", {"message_id": "msg-launch"}))
    assert "launch date" in body["body_text"]
    assert body["attachments"][0]["name"] == "brief.pdf"


@pytest.mark.asyncio
async def test_draft_stays_unsent(mail_fixture: None) -> None:
    saved = json.loads(
        await _mail(
            "mail.draft",
            {
                "to": ["client@brand.test"],
                "subject": "Re: Launch",
                "body": "Confirming Tuesday.",
                "source_message_ids": ["msg-launch"],
            },
        )
    )
    assert saved["status"] == "draft"
    assert sent_messages() == []


@pytest.mark.asyncio
async def test_send_parks_without_approval(mail_fixture: None) -> None:
    draft = json.loads(
        await _mail(
            "mail.draft",
            {"to": ["client@brand.test"], "subject": "Hi", "body": "Hello"},
        )
    )
    parked = await _mail("mail.send", {"draft_id": draft["draft_id"]})
    assert "approval" in parked.lower()
    assert sent_messages() == []


@pytest.mark.asyncio
async def test_send_after_approval_hits_fixture_outbox(mail_fixture: None) -> None:
    args = {"to": ["client@brand.test"], "subject": "Ship", "body": "Go live"}
    approval_id = mission_store.create_approval(
        mission_id="msn_mail",
        task_id="task_mail",
        agent_id="marketing",
        tool_name="mail.send",
        tool_arguments=args,
        risk="dangerous",
    )
    assert mission_store.decide_approval(approval_id, ApprovalDecision.APPROVED, decided_by="test")
    result = json.loads(await _mail("mail.send", args, approval_id=approval_id))
    assert result["status"] == "sent"
    assert len(sent_messages()) == 1


@pytest.mark.asyncio
async def test_fixture_adapter_send_without_approval_flag() -> None:
    reset_fixture()
    mailbox = get_fixture_mailbox()
    with pytest.raises(Exception) as exc:
        await mailbox.send(to=["a@b.com"], subject="x", body="y", approved=False)
    assert "approval" in str(exc.value).lower()