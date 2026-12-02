"""Every inventoried capability needs a disposition. Secrets and live mode stay out."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

_DISPOSITIONS = {"read", "control", "job", "ui_link", "excluded"}
_REFUSED_SETTINGS = {"mode", "live_orders"}
_ROOT = Path(__file__).resolve().parents[2]


class CoverageError(ValueError):
    """An inventory item has no usable disposition, or a setting is not allowed."""


def _load(name: str) -> dict[str, Any]:
    raw = yaml.safe_load((_ROOT / "config" / name).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise CoverageError(f"{name} must be a mapping")
    return raw


def gaps() -> list[str]:
    """Items with no disposition, and exclusions that do not say why."""
    inventory = _load("engine-inventory.yaml")
    coverage = _load("project-coverage.yaml")["items"]
    missing: list[str] = []
    for rows in inventory.values():
        for item in rows:
            record = coverage.get(item["id"])
            if not isinstance(record, dict) or record.get("disposition") not in _DISPOSITIONS:
                missing.append(item["id"])
                continue
            if record["disposition"] == "excluded" and not str(record.get("reason") or "").strip():
                missing.append(item["id"])
    return missing


def counts() -> dict[str, int]:
    coverage = _load("project-coverage.yaml")["items"]
    found = dict.fromkeys(_DISPOSITIONS, 0)
    for record in coverage.values():
        found[str(record["disposition"])] += 1
    found["uncovered"] = len(gaps())
    return found


def change_setting(key: str, *, secret: bool) -> str:
    """One non-secret setting may be proposed. Mode, live orders and secrets are refused."""
    if secret or key in _REFUSED_SETTINGS:
        raise CoverageError(f"{key} is not changed from this endpoint")
    return "proposed"


def rotate_key(*, enabled: bool, requested_at: datetime | None, now: datetime, value: str) -> dict[str, str]:
    """Key rotation is off. A value is never returned or stored."""
    del value
    if not enabled:
        raise CoverageError("key rotation is disabled")
    if requested_at is None or now - requested_at < timedelta(hours=24):
        raise CoverageError("key rotation is in cooldown")
    return {"status": "ready", "stored": "no"}
