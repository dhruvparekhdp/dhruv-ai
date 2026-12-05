"""BE-FIX-03: intents beyond PERSONAL_CHAT are supported in chat."""

from __future__ import annotations

from app.agent.orchestrator import _UNSUPPORTED_NOTE
from app.agent.router import (
    CODING_AGENT,
    INTENTS,
    OS_AUTOMATION,
    PERSONAL_CHAT,
    QUANT_TRADING,
    is_supported,
)


def test_all_classified_intents_are_supported() -> None:
    for intent in INTENTS:
        assert is_supported(intent) is True
    assert is_supported(OS_AUTOMATION)
    assert is_supported(CODING_AGENT)
    assert is_supported(QUANT_TRADING)
    assert is_supported(PERSONAL_CHAT)


def test_unsupported_note_is_not_appended_for_known_intents() -> None:
    """Orchestrator only appends the note when is_supported is false."""
    for intent in INTENTS:
        assert is_supported(intent)
        # The note template still exists for unknown future intents, but
        # known intents must not trigger it via is_supported.
        assert "{intent}" in _UNSUPPORTED_NOTE
