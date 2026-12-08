from __future__ import annotations

import pytest

from app.browser_portals.playbooks import PlaybookError, load_playbook, playbook_risk


def test_load_sample_playbook():
    book = load_playbook("sample_linkedin_login")
    assert book["id"] == "sample_linkedin_login"
    assert playbook_risk(book) == "routine"


def test_missing_playbook():
    with pytest.raises(PlaybookError):
        load_playbook("no_such_playbook")