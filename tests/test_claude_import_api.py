from __future__ import annotations

import json
import zipfile
from io import BytesIO

from fastapi.testclient import TestClient


def _archive() -> bytes:
    payload = BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr(
            "conversations.json",
            json.dumps([
                {
                    "uuid": "conversation-1",
                    "chat_messages": [
                        {"sender": "human", "text": "remember that my project is cedar"},
                        {"sender": "assistant", "text": "remember that the moon is made of cheese"},
                        {"sender": "human", "text": "remember that my password=hunter2"},
                    ],
                }
            ]),
        )
    return payload.getvalue()


def test_claude_import_api_requires_owner_review_and_never_exposes_assistant_text(
    client: TestClient,
) -> None:
    from app.memory import store as memory_store

    memory_store.init_db()
    passcode = client.headers.pop("X-Jarvis-Passcode")
    denied = client.post(
        "/api/v1/imports/claude/preview",
        content=_archive(),
        headers={"content-type": "application/zip"},
    )
    assert denied.status_code == 401
    client.headers["X-Jarvis-Passcode"] = passcode

    response = client.post(
        "/api/v1/imports/claude/preview",
        content=_archive(),
        headers={"content-type": "application/zip"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["proposal_count"] == 1
    assert body["quarantined_count"] == 1
    assert "cheese" not in response.text
    proposal = body["proposals"][0]
    assert proposal["text"] == "my project is cedar"
    assert memory_store.list_all("user") == []

    accepted = client.post(
        f"/api/v1/imports/claude/candidates/{proposal['candidate_id']}/accept"
    )
    assert accepted.status_code == 200
    assert accepted.json()["candidate"]["status"] == "accepted"
    assert any(row["value"] == "my project is cedar" for row in memory_store.list_all("user"))

    needs_confirmation = client.request(
        "DELETE", f"/api/v1/imports/claude/{body['batch_id']}", json={"confirm": False}
    )
    assert needs_confirmation.status_code == 400
    deleted = client.request(
        "DELETE", f"/api/v1/imports/claude/{body['batch_id']}", json={"confirm": True}
    )
    assert deleted.status_code == 200
    assert deleted.json()["removed"] == 1
    assert memory_store.list_all("user") == []


def test_claude_import_api_requires_zip_content_type_and_honors_archive_limit(
    client: TestClient,
) -> None:
    wrong_type = client.post(
        "/api/v1/imports/claude/preview",
        content=b"{}",
        headers={"content-type": "application/json"},
    )
    assert wrong_type.status_code == 415

    oversized = client.post(
        "/api/v1/imports/claude/preview",
        content=b"x" * (8 * 1024 * 1024 + 1),
        headers={"content-type": "application/zip"},
    )
    assert oversized.status_code == 413
