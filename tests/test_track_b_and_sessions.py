"""Tests for Track B HF Space routing, fallback, and Gemini-style session history."""

from __future__ import annotations

from dataclasses import replace

from app.agent.engines import EngineError, EngineResult, EngineRouter, TrackBEngine
from app.core.config import get_settings
from app.core.telemetry import telemetry


def test_track_b_split_think() -> None:
    answer, thinking = TrackBEngine._split_think(
        "<think>Step 1: 120 + 15 = 135</think>\n120 + 15 = **135**"
    )
    assert answer == "120 + 15 = **135**"
    assert thinking == "Step 1: 120 + 15 = 135"


def test_track_b_primary_and_fallback_to_echo(monkeypatch) -> None:
    base = get_settings()
    settings = replace(
        base,
        track_b_space_id="dhruvdp/dhruv-ai",
        track_b_model="dhruvdp/dhruv-ai-qwen35-9b",
        groq_api_key="",
        gemini_api_key="",
        ollama_enabled=False,
    )
    router = EngineRouter(settings=settings)
    assert "track_b" in router.available()
    assert not router.is_degraded

    # 1) Track B succeeds when primary works
    monkeypatch.setattr(
        router.track_b,
        "chat",
        lambda messages, tools=None, max_tokens=1200: EngineResult(
            text="135",
            provider="TRACK_B",
            model="dhruvdp/dhruv-ai-qwen35-9b",
            reasoning="120+15=135",
        ),
    )
    res = router.chat(messages=[{"role": "user", "content": "120 + 15"}])
    assert res.provider == "TRACK_B"
    assert res.text == "135"
    assert res.fallbacks == []

    # 2) Track B fails (or tools requested) -> automatically falls back to ECHO
    def _fail(*args, **kwargs):
        raise EngineError("Space quota exceeded")

    monkeypatch.setattr(router.track_b, "chat", _fail)
    res2 = router.chat(messages=[{"role": "user", "content": "hi"}])
    assert res2.provider == "ECHO"
    assert any("TRACK_B" in fb for fb in res2.fallbacks)


def test_sessions_list_and_turns(tmp_path, monkeypatch) -> None:
    db_file = tmp_path / "test_sessions.db"
    monkeypatch.setenv("JARVIS_DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        telemetry.init_db()
        s1 = telemetry.start_session(client_type="WEB_PWA", user_agent="pytest")
        telemetry.log_trajectory(
            session_id=s1,
            intent_category="GENERAL",
            user_prompt="Hello Dhruv AI",
            system_prompt="sys",
            model_provider="TRACK_B",
            model_name="dhruvdp/dhruv-ai-qwen35-9b",
            agent_reasoning="thinking",
            raw_llm_response="Hi Dhruv!",
            latency_ms=120,
            execution_success=True,
        )
        sessions = telemetry.list_sessions(limit=10)
        assert any(s["session_id"] == s1 and s["title"] == "Hello Dhruv AI" and s["turn_count"] == 1 for s in sessions)
        turns = telemetry.list_turns(s1, limit=10)
        assert len(turns) == 1
        assert turns[0]["user"] == "Hello Dhruv AI"
        assert turns[0]["assistant"] == "Hi Dhruv!"
        assert turns[0]["provider"] == "TRACK_B"
    finally:
        get_settings.cache_clear()
