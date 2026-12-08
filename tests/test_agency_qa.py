from __future__ import annotations

from app.agency_qa.gate import qa_content


def test_qa_empty_body():
    assert qa_content({"body": "   "}) == ["empty_body"]


def test_qa_missing_utm_when_tracking():
    issues = qa_content({"body": "Hello https://example.com", "track_links": True})
    assert "missing_utm" in issues


def test_qa_passes_with_utm():
    assert (
        qa_content(
            {
                "body": "See https://example.com?utm_source=newsletter",
                "track_links": True,
            }
        )
        == []
    )