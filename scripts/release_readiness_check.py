"""Offline release-readiness verification for Dhruv-AI (Sprint S12).

Checks repository invariants that can be verified offline without network
access, provider keys, or EC2 SSH credentials, and emits a JSON report that
explicitly lists pending owner sign-off gates.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml
from fastapi.testclient import TestClient

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent

TRACKER_FILES: tuple[str, ...] = (
    "docs/DHRUV-AI-PLANNED.md",
    "docs/DHRUV-AI-COMPLETED-PENDING-MERGE.md",
    "docs/DHRUV-AI-MERGED.md",
    "docs/DHRUV-AI-TESTED-BY-DHRUV.md",
)

REQUIRED_CI_GATES: tuple[str, ...] = (
    "lint",
    "test-sqlite",
    "test-postgres",
    "security",
    "ci-ok",
)

PROTECTED_API_ROUTES: tuple[str, ...] = (
    "/api/v1/missions",
    "/api/v1/memory",
    "/api/v1/agents",
    "/api/v1/settings/providers",
)

PENDING_OWNER_SIGNOFF: tuple[dict[str, str], ...] = (
    {
        "gate": "postgres_16_local_run",
        "status": "pending",
        "detail": "Run full pytest suite against Postgres 16 (JARVIS_TEST_DATABASE_URL).",
    },
    {
        "gate": "ec2_served_sha_verification",
        "status": "pending",
        "detail": "Compare served EC2 SHA against merged origin/main SHA after deploy.",
    },
    {
        "gate": "manual_owner_acceptance",
        "status": "pending",
        "detail": "Record Dhruv's manual acceptance in docs/DHRUV-AI-TESTED-BY-DHRUV.md.",
    },
)


def check_tracker_files(root: Path = ROOT) -> dict[str, Any]:
    """Verify all four Dhruv-AI tracker files exist and are non-empty."""
    missing: list[str] = []
    empty: list[str] = []
    present: list[str] = []
    for rel in TRACKER_FILES:
        path = root / rel
        if not path.is_file():
            missing.append(rel)
        elif not path.read_text(encoding="utf-8").strip():
            empty.append(rel)
        else:
            present.append(rel)
    return {
        "ok": not missing and not empty,
        "present": present,
        "missing": missing,
        "empty": empty,
    }


def check_ci_workflow(root: Path = ROOT) -> dict[str, Any]:
    """Verify CI gates and main-only deploy guard in .github/workflows/ci.yml."""
    workflow_path = root / ".github/workflows/ci.yml"
    if not workflow_path.is_file():
        return {"ok": False, "error": "missing .github/workflows/ci.yml"}

    data = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {"ok": False, "error": "invalid workflow YAML"}

    jobs = data.get("jobs")
    if not isinstance(jobs, dict):
        return {"ok": False, "error": "workflow has no jobs mapping"}

    deploy_job = jobs.get("deploy-dev")
    if not isinstance(deploy_job, dict):
        return {"ok": False, "error": "missing deploy-dev job"}

    raw_needs = deploy_job.get("needs", [])
    deploy_needs = [raw_needs] if isinstance(raw_needs, str) else list(raw_needs)
    missing_needs = [gate for gate in REQUIRED_CI_GATES if gate not in deploy_needs]

    ci_ok_job = jobs.get("ci-ok")
    ci_ok_needs: list[str] = []
    if isinstance(ci_ok_job, dict):
        raw_ci_ok_needs = ci_ok_job.get("needs", [])
        ci_ok_needs = (
            [raw_ci_ok_needs] if isinstance(raw_ci_ok_needs, str) else list(raw_ci_ok_needs)
        )
    missing_ci_ok_needs = [
        gate for gate in REQUIRED_CI_GATES if gate != "ci-ok" and gate not in ci_ok_needs
    ]

    deploy_if = str(deploy_job.get("if", ""))
    main_only = "github.ref == 'refs/heads/main'" in deploy_if

    ok = not missing_needs and not missing_ci_ok_needs and main_only
    return {
        "ok": ok,
        "deploy_needs": deploy_needs,
        "missing_deploy_needs": missing_needs,
        "ci_ok_needs": ci_ok_needs,
        "missing_ci_ok_needs": missing_ci_ok_needs,
        "deploy_main_only": main_only,
    }


def check_app_boot_and_auth(client: TestClient | None = None) -> dict[str, Any]:
    """Verify app boots cleanly, health/ready are public 200, and /api/v1/* rejects unauth 401."""

    def _run(tc: TestClient) -> dict[str, Any]:
        health_status = tc.get("/health").status_code
        ready_status = tc.get("/ready").status_code
        protected_statuses = {
            route: tc.get(route).status_code for route in PROTECTED_API_ROUTES
        }
        ok = (
            health_status == 200
            and ready_status == 200
            and all(code == 401 for code in protected_statuses.values())
        )
        return {
            "ok": ok,
            "health_status": health_status,
            "ready_status": ready_status,
            "protected_statuses": protected_statuses,
        }

    if client is not None:
        return _run(client)

    from app.main import app

    with TestClient(app) as tc:
        return _run(tc)


def build_readiness_report(
    root: Path = ROOT,
    client: TestClient | None = None,
) -> dict[str, Any]:
    """Run all offline release-readiness checks and return a structured report."""
    checks = {
        "tracker_files": check_tracker_files(root),
        "ci_workflow": check_ci_workflow(root),
        "app_boot_and_auth": check_app_boot_and_auth(client),
    }
    all_ok = all(bool(item.get("ok")) for item in checks.values())
    return {
        "sprint": "S12",
        "offline_checks_passed": all_ok,
        "checks": checks,
        "pending_owner_signoff": list(PENDING_OWNER_SIGNOFF),
    }


def main() -> int:
    report = build_readiness_report()
    print(json.dumps(report, indent=2))
    return 0 if report["offline_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
