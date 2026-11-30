from __future__ import annotations

import pytest
from typing import Any, NoReturn

from app.agent.orchestrator import _conversation_context
from app.core.telemetry import telemetry


def test_conversation_context_includes_recent_session_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        telemetry,
        "recent_turns",
        lambda session_id, limit=8: [
            {"user": "remember codeword violet", "assistant": "I will use violet in this chat."}
        ],
    )

    context = _conversation_context("sess_test")
    assert "User: remember codeword violet" in context
    assert "Assistant: I will use violet in this chat." in context
    assert "context only" in context


def test_conversation_context_fails_open_when_history_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args: Any, **_kwargs: Any) -> NoReturn:
        raise RuntimeError("database details must not escape")

    monkeypatch.setattr(telemetry, "recent_turns", fail)
    assert _conversation_context("sess_test") == ""
