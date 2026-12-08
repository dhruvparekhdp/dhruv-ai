"""Session turns enter the prompt only through brain_context.assemble (D-061)."""

from __future__ import annotations

from typing import Any, NoReturn

import pytest

from app.brain import context as brain_context
from app.core.telemetry import telemetry


def test_assemble_includes_recent_session_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        telemetry,
        "list_turns",
        lambda session_id, limit=14: [
            {
                "user": "remember codeword violet",
                "assistant": "I will use violet in this chat.",
                "trajectory_id": "t1",
                "created_at": "2026-12-08T00:00:00+00:00",
            }
        ],
    )
    monkeypatch.setattr(brain_context, "_memories", lambda _q: ([], False))
    monkeypatch.setattr(brain_context, "_mood", lambda _s: None)

    assembled = brain_context.assemble(
        session_id="sess_test",
        user_prompt="what was the codeword?",
        capability_prompt="You are Jarvis.",
        include_memory=True,
    )
    blob = "\n".join(m["content"] for m in assembled.messages)
    assert "remember codeword violet" in blob
    assert "I will use violet in this chat." in blob
    # Planted once — not duplicated by a second orchestrator helper.
    assert blob.count("codeword violet") == 1


def test_assemble_fails_open_when_history_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args: Any, **_kwargs: Any) -> NoReturn:
        raise RuntimeError("database details must not escape")

    monkeypatch.setattr(telemetry, "list_turns", fail)
    monkeypatch.setattr(brain_context, "_memories", lambda _q: ([], False))
    monkeypatch.setattr(brain_context, "_mood", lambda _s: None)

    assembled = brain_context.assemble(
        session_id="sess_test",
        user_prompt="hi",
        capability_prompt="You are Jarvis.",
    )
    assert assembled.messages[-1]["content"] == "hi"
