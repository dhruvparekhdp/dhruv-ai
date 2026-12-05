"""Sprint S12 offline release-readiness verification tests."""

from __future__ import annotations

import importlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from scripts.release_readiness_check import (
    PROTECTED_API_ROUTES,
    REQUIRED_CI_GATES,
    TRACKER_FILES,
    build_readiness_report,
    check_app_boot_and_auth,
    check_ci_workflow,
    check_tracker_files,
)


def test_tracker_files_exist_and_non_empty() -> None:
    result = check_tracker_files()
    assert result["ok"] is True
    assert result["missing"] == []
    assert result["empty"] == []
    assert tuple(result["present"]) == TRACKER_FILES


def test_tracker_files_detects_missing_and_empty(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "DHRUV-AI-PLANNED.md").write_text("# Planned\n", encoding="utf-8")
    (docs / "DHRUV-AI-MERGED.md").write_text("   \n", encoding="utf-8")

    result = check_tracker_files(root=tmp_path)
    assert result["ok"] is False
    assert "docs/DHRUV-AI-MERGED.md" in result["empty"]
    assert "docs/DHRUV-AI-COMPLETED-PENDING-MERGE.md" in result["missing"]
    assert "docs/DHRUV-AI-TESTED-BY-DHRUV.md" in result["missing"]


def test_ci_workflow_gates_and_main_only_deploy() -> None:
    result = check_ci_workflow()
    assert result["ok"] is True
    assert result["missing_deploy_needs"] == []
    assert result["missing_ci_ok_needs"] == []
    assert result["deploy_main_only"] is True
    for gate in REQUIRED_CI_GATES:
        assert gate in result["deploy_needs"]


@pytest.fixture
def unauth_client(env: None) -> Iterator[TestClient]:
    """TestClient booted against the isolated test DB with no auth headers."""
    import app.agent.orchestrator as orchestrator_module
    import app.main as main_module

    importlib.reload(orchestrator_module)
    importlib.reload(main_module)

    with TestClient(main_module.app) as tc:
        yield tc


def test_app_boots_and_enforces_auth(unauth_client: TestClient) -> None:
    result = check_app_boot_and_auth(client=unauth_client)
    assert result["ok"] is True
    assert result["health_status"] == 200
    assert result["ready_status"] == 200
    for route in PROTECTED_API_ROUTES:
        assert result["protected_statuses"][route] == 401


def test_readiness_report_json_and_pending_signoff(unauth_client: TestClient) -> None:
    report: dict[str, Any] = build_readiness_report(client=unauth_client)
    encoded = json.dumps(report)
    decoded = json.loads(encoded)

    assert decoded["sprint"] == "S12"
    assert decoded["offline_checks_passed"] is True
    assert decoded["checks"]["tracker_files"]["ok"] is True
    assert decoded["checks"]["ci_workflow"]["ok"] is True
    assert decoded["checks"]["app_boot_and_auth"]["ok"] is True

    gates = {item["gate"]: item for item in decoded["pending_owner_signoff"]}
    assert "postgres_16_local_run" in gates
    assert "ec2_served_sha_verification" in gates
    assert "manual_owner_acceptance" in gates
    assert "docs/DHRUV-AI-TESTED-BY-DHRUV.md" in gates["manual_owner_acceptance"]["detail"]
    assert all(item["status"] == "pending" for item in gates.values())
