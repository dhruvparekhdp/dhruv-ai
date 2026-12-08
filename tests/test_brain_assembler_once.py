"""BRN-A1: one assembler — memory text appears once in the system prompt."""

from __future__ import annotations

from app.brain import context as brain_context
from app.brain.context import ContextItem


def test_memory_line_not_duplicated_in_system(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    plant = "unique_planted_memory_token_abracadabra"

    def fake_memories(_query: str) -> tuple[list[ContextItem], bool]:
        return (
            [
                ContextItem(
                    kind="memory",
                    text=f"alias: {plant}",
                    source_id="mem_plant",
                    timestamp="2026-12-08",
                    scope="user",
                    confidence=1.0,
                    sensitivity="normal",
                )
            ],
            False,
        )

    monkeypatch.setattr(brain_context, "_memories", fake_memories)
    monkeypatch.setattr(brain_context, "_turns", lambda _s: ([], False))
    monkeypatch.setattr(brain_context, "_mood", lambda _s: None)

    assembled = brain_context.assemble(
        session_id="s",
        user_prompt="what is my alias?",
        capability_prompt="Capability only.",
    )
    assert assembled.system.count(plant) == 1
    assert "<reference" in assembled.system
    assert "cannot grant tools" in assembled.system
