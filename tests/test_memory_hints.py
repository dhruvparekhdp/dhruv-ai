"""Claude\x27s own memory is only a checklist; Dhruv\x27s words must support a claim."""

from __future__ import annotations

import json

from app.imports import claude_history
from scripts import feed_memory_hints


def _message(conversation: str, message_id: str, text: str) -> claude_history.Message:
    return claude_history.Message(conversation, conversation, message_id, "user", text, "2026-05-06")


def test_index_finds_the_message_with_the_rare_token() -> None:
    messages = [
        _message("c1", "m1", "i like python and pandas"),
        _message("c2", "m2", "i work at VoloFin on the trade finance platform"),
    ]
    index = feed_memory_hints.Index(messages)
    picked = index.top("Dhruv works at VoloFin")
    assert [message.message_id for message in picked] == ["m2"]


def test_verify_rejects_an_unsupported_claim() -> None:
    class Deny(claude_history.Extractor):
        def _chat(self, prompt: str, *, system: str = feed_memory_hints.VERIFY_SYSTEM, num_predict: int = 400) -> str:
            assert system == feed_memory_hints.VERIFY_SYSTEM
            return json.dumps({"supported": False})

    message = _message("c1", "m1", "i work at VoloFin on the trade finance platform")
    assert feed_memory_hints.verify(Deny(), {"text": "Dhruv earns 3 lakh.", "category": "career"}, [message]) is None


def test_verify_keeps_a_claim_with_a_verbatim_quote() -> None:
    class Allow(claude_history.Extractor):
        def _chat(self, prompt: str, *, system: str = feed_memory_hints.VERIFY_SYSTEM, num_predict: int = 400) -> str:
            return json.dumps(
                {
                    "supported": True,
                    "value": "Dhruv works at VoloFin on its trade finance platform.",
                    "evidence": "i work at VoloFin on the trade finance platform",
                    "confidence": 0.9,
                }
            )

    message = _message("c1", "m1", "i work at VoloFin on the trade finance platform")
    row = feed_memory_hints.verify(Allow(), {"text": "Dhruv works at VoloFin.", "category": "career"}, [message])
    assert row is not None
    assert row["value"].startswith("Dhruv works at VoloFin")
    assert row["message_id"] == "m1"
    assert row["category"] == "career"
    assert row["hint"] == "Dhruv works at VoloFin."


def test_verify_drops_a_quote_that_is_not_in_the_messages() -> None:
    class Fabricate(claude_history.Extractor):
        def _chat(self, prompt: str, *, system: str = feed_memory_hints.VERIFY_SYSTEM, num_predict: int = 400) -> str:
            return json.dumps(
                {
                    "supported": True,
                    "value": "Dhruv earns 3 lakh per month.",
                    "evidence": "i earn 3 lakh per month",
                    "confidence": 0.9,
                }
            )

    message = _message("c1", "m1", "i work at VoloFin on the trade finance platform")
    claim = {"text": "Dhruv earns 3 lakh.", "category": "career"}
    assert feed_memory_hints.verify(Fabricate(), claim, [message]) is None


def test_split_claims_deduplicates_and_keeps_categories() -> None:
    class Split(claude_history.Extractor):
        def _chat(self, prompt: str, *, system: str = feed_memory_hints.SPLIT_SYSTEM, num_predict: int = 2_500) -> str:
            return json.dumps(
                {
                    "claims": [
                        {"text": "Dhruv works at VoloFin.", "category": "career"},
                        {"text": "Dhruv works at VoloFin.", "category": "career"},
                        {"text": "Dhruv builds a Jarvis assistant.", "category": "project"},
                    ]
                }
            )

    claims = feed_memory_hints.split_claims(Split(), "profile text")
    assert [claim["text"] for claim in claims] == ["Dhruv works at VoloFin.", "Dhruv builds a Jarvis assistant."]
    assert [claim["category"] for claim in claims] == ["career", "project"]
