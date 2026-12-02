"""Brain Core: continuity, review, episodes, procedures, and routing."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.brain import init_db
from app.brain.evaluate import CASES, run


def test_follow_up_uses_server_history(client: TestClient, session_id: str) -> None:
    first = client.post(
        "/api/v1/command",
        json={"session_id": session_id, "prompt": "remember that the project code word is amber"},
    )
    assert first.status_code == 200
    body = first.json()
    assert body["memory_candidate_id"]
    assert body["persona_version"]
    assert body["route"] in {"echo", "local", "external", "deterministic"}
    assert body["escalations"] == 0

    from app.brain import context

    same = context.assemble(
        session_id=session_id, user_prompt="what was it?", capability_prompt="cap",
        include_memory=False,
    )
    assert "amber" in " ".join(message["content"] for message in same.messages)
    assert "current user message overrides" in same.system
    other = client.post("/api/v1/session/start", json={}).json()["session_id"]
    isolated = context.assemble(
        session_id=other, user_prompt="what was it?", capability_prompt="cap",
        include_memory=False,
    )
    assert "amber" not in " ".join(message["content"] for message in isolated.messages)


def test_candidate_accept_and_episode_are_reviewable(client: TestClient, session_id: str) -> None:
    init_db()
    created = client.post(
        "/api/v1/command",
        json={"session_id": session_id, "prompt": "remember that I prefer dark mode"},
    )
    candidate_id = created.json()["memory_candidate_id"]
    listed = client.get("/api/v1/memory/candidates")
    assert listed.status_code == 200
    assert any(row["candidate_id"] == candidate_id for row in listed.json()["candidates"])
    assert client.get("/api/v1/memory/search?q=dark").json()["results"] == []

    accepted = client.post(f"/api/v1/memory/candidates/{candidate_id}/accept")
    assert accepted.status_code == 200
    found = client.get("/api/v1/memory/search?q=dark&scope=user").json()
    assert found["results"][0]["value"] == "I prefer dark mode"

    episode = client.post(f"/api/v1/brain/episodes/consolidate?session_id={session_id}")
    assert episode.status_code == 200
    first_id = episode.json()["episode"]["episode_id"]
    again = client.post(f"/api/v1/brain/episodes/consolidate?session_id={session_id}")
    assert again.json()["episode"]["episode_id"] == first_id


def test_feedback_reason_and_catalog(client: TestClient, session_id: str) -> None:
    turn = client.post("/api/v1/command", json={"session_id": session_id, "prompt": "hi"}).json()
    rated = client.post(
        "/api/v1/feedback",
        json={"trajectory_id": turn["trajectory_id"], "rating": -1, "reason": "inaccurate"},
    )
    assert rated.status_code == 200
    assert rated.json()["reason"] == "inaccurate"
    bad = client.post(
        "/api/v1/feedback",
        json={"trajectory_id": turn["trajectory_id"], "rating": 1, "reason": "nope"},
    )
    assert bad.status_code == 400
    catalog = client.get("/api/v1/brain/evaluate")
    assert catalog.status_code == 200
    assert catalog.json()["count"] >= 30


def test_evaluation_set_passes(agents: object) -> None:
    init_db()
    report = run()
    assert len(CASES) >= 30
    failed = [item for item in report["results"] if not item["passed"]]
    assert report["failed"] == 0, failed
    assert set(report["by_category"]) >= {
        "continuity", "privacy", "preference", "correction", "stale",
        "uncertainty", "disagreement", "ambiguity", "episode", "feedback",
        "procedure", "routing",
    }
