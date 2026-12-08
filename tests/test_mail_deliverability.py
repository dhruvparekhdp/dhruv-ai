from __future__ import annotations

from app.mail.deliverability import clear_suppression, is_suppressed, scorecard, suppress


def test_suppression_and_scorecard_stub():
    clear_suppression()
    assert is_suppressed("User@Example.com") is False
    suppress("user@example.com", reason="bounce")
    assert is_suppressed("USER@example.com") is True
    card = scorecard("example.com")
    assert card["status"] == "stub"
    assert card["domain"] == "example.com"
    assert scorecard("")["status"] == "unavailable"