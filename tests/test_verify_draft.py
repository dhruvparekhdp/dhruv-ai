"""Pragmatic verify_draft numeric grounding."""

from __future__ import annotations

from app.agent.verify import strip_unsupported_numbers, verify_draft


def test_supported_number_stays() -> None:
    draft = "Revenue grew 42% last quarter."
    evidence = ["metric revenue_growth=42%"]
    result = verify_draft(draft, evidence)
    assert result["checked"] is True
    assert result["unsupported"] == []
    assert result["removed"] == []


def test_unsupported_number_is_marked_for_removal() -> None:
    draft = "The balance is 10 lakh and growth was 99%."
    evidence = ["balance note: about five lakh"]
    result = verify_draft(draft, evidence)
    assert "10" in result["unsupported"] or "99%" in result["unsupported"]
    stripped = strip_unsupported_numbers(draft, result)
    assert "99%" not in stripped


def test_empty_evidence_strips_all_numeric_claims() -> None:
    draft = "You owe 1,250 rupees."
    result = verify_draft(draft, [])
    assert result["removed"]
    stripped = strip_unsupported_numbers(draft, result)
    assert "1,250" not in stripped
    assert "rupees" in stripped