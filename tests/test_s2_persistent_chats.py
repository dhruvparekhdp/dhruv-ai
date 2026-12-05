"""Sprint S2 tests: persistent chats, groups, and strict session isolation."""

from __future__ import annotations

from typing import Any

from app.core.db import execute_script, get_conn
from app.core.telemetry import TelemetryEngine


def test_create_rename_group_list_filter_and_paginate(client: Any) -> None:
    r1 = client.post("/api/v1/session/start", json={"title": "Alpha"})
    r2 = client.post("/api/v1/session/start", json={"title": "Beta", "group_name": "work"})
    r3 = client.post("/api/v1/session/start", json={})
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r3.status_code == 201
    s1 = r1.json()["session_id"]
    s2 = r2.json()["session_id"]
    s3 = r3.json()["session_id"]

    # Rename s3 and assign groups to s1 and s3
    p1 = client.patch(
        f"/api/v1/session/{s1}",
        json={"title": "Alpha Renamed", "group_name": "work"},
    )
    assert p1.status_code == 200
    assert p1.json()["session"]["title"] == "Alpha Renamed"
    assert p1.json()["session"]["group_name"] == "work"

    p3 = client.patch(
        f"/api/v1/session/{s3}",
        json={"title": "Gamma", "group_name": "personal"},
    )
    assert p3.status_code == 200
    assert p3.json()["session"]["title"] == "Gamma"
    assert p3.json()["session"]["group_name"] == "personal"

    # List all ordered by updated_at DESC (s3 was updated last, then s1, then s2)
    listed = client.get("/api/v1/sessions")
    assert listed.status_code == 200
    body = listed.json()
    assert body["count"] == 3
    ids = [item["session_id"] for item in body["sessions"]]
    assert ids == [s3, s1, s2]

    # Filter by group_name
    work_only = client.get("/api/v1/sessions", params={"group_name": "work"})
    assert work_only.status_code == 200
    assert [item["session_id"] for item in work_only.json()["sessions"]] == [s1, s2]

    personal_only = client.get("/api/v1/sessions", params={"group_name": "personal"})
    assert personal_only.status_code == 200
    assert [item["session_id"] for item in personal_only.json()["sessions"]] == [s3]

    # Paginate
    page1 = client.get("/api/v1/sessions", params={"limit": 2, "offset": 0})
    page2 = client.get("/api/v1/sessions", params={"limit": 2, "offset": 2})
    assert [item["session_id"] for item in page1.json()["sessions"]] == [s3, s1]
    assert [item["session_id"] for item in page2.json()["sessions"]] == [s2]


def test_validation_not_found_and_auth_guards(client: Any) -> None:
    created = client.post("/api/v1/session/start", json={})
    sid = created.json()["session_id"]

    # Unauthorized (401) when passcode header is cleared/wrong
    bad_headers = {"X-Jarvis-Passcode": "wrong-passcode"}
    assert client.get("/api/v1/sessions", headers=bad_headers).status_code == 401
    assert client.patch(f"/api/v1/session/{sid}", json={"title": "Nope"}, headers=bad_headers).status_code == 401
    assert client.get(f"/api/v1/session/{sid}/messages", headers=bad_headers).status_code == 401

    # Empty / whitespace-only title rejected with 422
    assert client.patch(f"/api/v1/session/{sid}", json={"title": ""}).status_code == 422
    assert client.patch(f"/api/v1/session/{sid}", json={"title": "   \t "}).status_code == 422

    # Unknown session ID returns 404
    assert client.patch("/api/v1/session/sess_unknown", json={"title": "Valid"}).status_code == 404
    assert client.get("/api/v1/session/sess_unknown/messages").status_code == 404


def test_transcript_persistence_and_session_isolation(client: Any) -> None:
    s1 = client.post("/api/v1/session/start", json={"title": "Chat One"}).json()["session_id"]
    s2 = client.post("/api/v1/session/start", json={"title": "Chat Two"}).json()["session_id"]

    # Send turns in each session
    c1 = client.post(
        "/api/v1/command",
        json={"session_id": s1, "prompt": "secret alpha message"},
    )
    assert c1.status_code == 200
    c2 = client.post(
        "/api/v1/command",
        json={"session_id": s2, "prompt": "secret beta message"},
    )
    assert c2.status_code == 200

    # Transcript for s1 contains only s1's turn
    m1 = client.get(f"/api/v1/session/{s1}/messages")
    assert m1.status_code == 200
    m1_body = m1.json()
    assert m1_body["count"] == 1
    assert m1_body["messages"][0]["user"] == "secret alpha message"
    assert "secret beta message" not in str(m1_body["messages"])

    # Transcript for s2 contains only s2's turn
    m2 = client.get(f"/api/v1/session/{s2}/messages")
    assert m2.status_code == 200
    m2_body = m2.json()
    assert m2_body["count"] == 1
    assert m2_body["messages"][0]["user"] == "secret beta message"
    assert "secret alpha message" not in str(m2_body["messages"])


def test_old_sessions_schema_migrates_cleanly(env: Any) -> None:
    """A pre-S2 `sessions` table without title/group_name/updated_at migrates in place."""
    with get_conn() as conn:
        execute_script(
            conn,
            """
            DROP TABLE IF EXISTS sessions;
            CREATE TABLE sessions (
                session_id   TEXT PRIMARY KEY,
                created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                client_type  TEXT,
                user_agent   TEXT
            );
            INSERT INTO sessions (session_id, created_at, client_type, user_agent)
            VALUES ('sess_legacy', '2026-01-01T00:00:00+00:00', 'WEB_PWA', 'legacy-ua');
            """,
        )

    engine = TelemetryEngine()
    engine.init_db()

    sessions = engine.list_sessions()
    assert len(sessions) == 1
    assert sessions[0]["session_id"] == "sess_legacy"
    assert sessions[0]["title"] == ""
    assert sessions[0]["group_name"] == ""
    assert sessions[0]["updated_at"] == sessions[0]["created_at"]

    updated = engine.update_session("sess_legacy", title="Migrated Chat", group_name="archive")
    assert updated is not None
    assert updated["title"] == "Migrated Chat"
    assert updated["group_name"] == "archive"
