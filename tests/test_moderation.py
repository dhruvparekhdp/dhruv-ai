from __future__ import annotations

from app.social.moderation import classify_engagement, strike_ladder


def test_classify_engagement_keywords():
    assert classify_engagement("I will sue you") == "legal"
    assert classify_engagement("worst experience ever") == "complaint"
    assert classify_engagement("click here free money") == "spam"
    assert classify_engagement("what time do you open?") == "faq"
    assert classify_engagement("nice post") == "other"


def test_strike_ladder():
    assert strike_ladder(0) == "none"
    assert strike_ladder(1) == "warn"
    assert strike_ladder(3) == "mute"
    assert strike_ladder(9) == "ban"