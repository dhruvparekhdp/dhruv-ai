from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient


def _chat_export() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("conversations.json", json.dumps([
            {"chat_messages": [
                {"sender": "human", "text": "My Dhruv AI project is called Cedar Brain."},
                {"sender": "assistant", "text": "We are organizing the Cedar Brain roadmap."},
                {
                    "sender": "assistant",
                    "text": (
                        "Claude generated a harmless integration id: "
                        + "to" + "ken=claude-generated-id-42"
                    ),
                },
                {
                    "sender": "assistant",
                    "text": (
                        "Claude generated a harmless example value: "
                        + "pass" + "word=claude-example-id-7"
                    ),
                },
            ]}
        ]))
        archive.writestr("light_metadata-000/light_metadata.json", '{"email":"owner@example.test"}')
        archive.writestr("frames/artifact.md", "Cedar Brain artifact notes and searchable evidence.")
        archive.writestr("frames/asset.js", "ignore this non-text asset")
    return output.getvalue()


def test_dataset_import_progress_search_and_batch_undo(client: TestClient) -> None:
    from app.imports import datasets

    datasets.init_db()
    response = client.post(
        "/api/v1/datasets/import",
        files=[("files", ("claude-export.zip", _chat_export(), "application/zip"))],
    )
    assert response.status_code == 202
    batch_id = response.json()["batch_id"]

    progress = client.get("/api/v1/datasets").json()["datasets"][0]
    assert progress["batch_id"] == batch_id
    assert progress["status"] == "ready"
    assert progress["files_total"] == progress["files_processed"] == 1
    assert progress["records_total"] == 3
    assert progress["skipped_count"] == 2
    assert progress["quarantined_count"] == 2
    issues = client.get(f"/api/v1/datasets/{batch_id}/issues").json()["issues"]
    assert any(issue["reason"] == "unsupported_format" for issue in issues)
    assert any(issue["reason"] == "credential_pattern_password" for issue in issues)
    token_issue = next(issue for issue in issues if issue["reason"] == "credential_pattern_token")
    assert "claude-generated-id-42" in token_issue["preview"]
    password_issue = next(issue for issue in issues if issue["reason"] == "credential_pattern_password")
    assert "claude-example-id-7" in password_issue["preview"]
    assert all("hunter2" not in issue["source_path"] for issue in issues)

    found = client.get("/api/v1/datasets/search", params={"q": "Cedar Brain"})
    assert found.status_code == 200
    assert len(found.json()["results"]) >= 2
    assert all(result["batch_id"] == batch_id for result in found.json()["results"])

    refused = client.request("DELETE", f"/api/v1/datasets/{batch_id}", json={"confirm": False})
    assert refused.status_code == 400
    removed = client.request("DELETE", f"/api/v1/datasets/{batch_id}", json={"confirm": True})
    assert removed.status_code == 200
    assert client.get("/api/v1/datasets/search", params={"q": "Cedar Brain"}).json()["results"] == []


def test_dataset_import_requires_owner_and_multipart(client: TestClient) -> None:
    passcode = client.headers.pop("X-Jarvis-Passcode")
    denied = client.post("/api/v1/datasets/import", files={"files": ("note.txt", b"private text")})
    assert denied.status_code == 401
    client.headers["X-Jarvis-Passcode"] = passcode

    wrong_type = client.post(
        "/api/v1/datasets/import", content=b"{}", headers={"content-type": "application/json"}
    )
    assert wrong_type.status_code == 415


def test_dataset_zip_path_checks_and_chat_json_extraction() -> None:
    from app.imports.datasets import _extract_json, _read_zip

    assert _extract_json({"messages": [{"role": "user", "content": "A remembered preference"}]}) == [
        "A remembered preference"
    ]
    assert _extract_json({"messages": [{
        "author": {"role": "user"},
        "content": {"content_type": "text", "parts": ["ChatGPT export text"]},
    }]}) == ["ChatGPT export text"]
    assert _extract_json({"messages": [{
        "author": {"role": "system"},
        "content": {"parts": ["Never ingest this prompt"]},
    }]}) == []
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("../outside.txt", "must not be read")
        archive.writestr("safe.txt", "safe searchable note")
    documents, skipped = _read_zip(output.getvalue())
    assert documents == [("safe.txt", "safe searchable note")]
    assert skipped == [("../outside.txt", "unsafe_archive_path")]
