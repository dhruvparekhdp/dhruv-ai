"""Chat answers through the assistant's tools and climbs the escalation ladder."""

from __future__ import annotations

from typing import Any

from tests.conftest import scripted_router, text_result, tool_result


def _chat(client: Any, script: list[Any], prompt: str = "hello") -> tuple[dict[str, Any], Any]:
    import app.agent.orchestrator as orchestrator_module

    router, engine = scripted_router(script)
    orchestrator_module.orchestrator.engines = router
    session = client.post("/api/v1/session/start", json={}).json()["session_id"]
    response = client.post("/api/v1/command", json={"session_id": session, "prompt": prompt})
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body, engine


def _offered(call: dict[str, Any]) -> set[str]:
    return {schema["function"]["name"] for schema in call["tools"] or []}


def test_chat_reads_the_latest_iphone_checkin(client: Any) -> None:
    client.post("/api/v1/devices/checkin", json={
        "device_id": "iphone-1", "name": "Dhruv's iPhone", "platform": "ios",
        "metrics": {"battery_level": 0.82, "charging": False},
    })
    body, engine = _chat(
        client, [tool_result("devices.status", {}), text_result("Your iPhone is at 82%.")]
    )

    assert body["response"] == "Your iPhone is at 82%."
    assert "devices.status" in _offered(engine.calls[0])
    tool_reply = engine.calls[1]["messages"][-1]
    assert tool_reply["role"] == "tool"
    assert "Dhruv's iPhone" in tool_reply["content"]
    assert "0.82" in tool_reply["content"]


def test_chat_runs_public_web_search_and_refuses_other_external_tools(client: Any) -> None:
    _, engine = _chat(
        client, [
            tool_result("web.search", {"query": "weather"}),
            text_result("Search is not configured."),
        ]
    )

    assert "web.search" in _offered(engine.calls[0])
    assert "http.check" not in _offered(engine.calls[0])
    assert not engine.calls[1]["messages"][-1]["content"].startswith("[denied")


def test_escalation_reruns_once_on_the_deep_chain(client: Any) -> None:
    body, engine = _chat(client, [
        tool_result("brain.escalate", {"reason": "multi-step"}),
        text_result("Handing off."),
        text_result("The careful answer."),
    ])

    assert body["response"] == "The careful answer."
    assert len(engine.calls) == 3
    # The deeper run cannot escalate again.
    assert "brain.escalate" not in _offered(engine.calls[2])


def test_proposed_mission_is_started_by_the_scheduler(client: Any) -> None:
    body, _ = _chat(client, [
        tool_result("missions.propose", {"goal": "Research Dhruv Atul Parekh, Mumbai"}),
        text_result("I'll research that."),
    ], prompt="who is Dhruv Atul Parekh, Mumbai")

    assert body["mission_id"].startswith("msn_")
    assert "waits for your approval" in body["response"]
    mission = client.get(f"/api/v1/missions/{body['mission_id']}").json()
    assert mission["goal"] == "Research Dhruv Atul Parekh, Mumbai"


def test_greeting_starts_no_mission(client: Any) -> None:
    body, _ = _chat(client, [text_result("Hi!")], prompt="hi")

    assert body["mission_id"] == ""
    assert client.get("/api/v1/missions").json()["count"] == 0


def test_missing_skill_is_filed_and_ranked(client: Any) -> None:
    request = {"skill": "Gmail Read", "need": "read my inbox", "example": "any mail from HDFC?"}
    for _ in range(2):
        _chat(client, [tool_result("skills.request", request), text_result("Filed.")])

    listed = client.get("/api/v1/skill-requests").json()
    assert listed["count"] == 1
    gap = listed["requests"][0]
    assert gap["skill"] == "gmail_read"
    assert gap["times_hit"] == 2
    assert gap["status"] == "open"

    patched = client.patch(f"/api/v1/skill-requests/{gap['request_id']}", json={"status": "planned"})
    assert patched.status_code == 200
    assert client.get("/api/v1/skill-requests?status=open").json()["count"] == 0


def test_mission_agents_never_get_the_chat_ladder(agents: Any) -> None:
    for definition in agents.all():
        assert not {"brain.escalate", "missions.propose", "skills.request"} & set(definition.tools)
