"""Refuse a publish, and refuse a clone that leaves the workspace root."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit


class WorkshopRefusedError(RuntimeError):
    """The workshop does not publish code or leave its root."""


_PUBLISH = {"push", "pull_request", "merge", "deploy"}


def refuse_publish(action: str) -> None:
    if action in _PUBLISH:
        raise WorkshopRefusedError(f"the workshop does not {action}")


def allow_clone(url: str, *, allowlist: set[str] | None = None) -> str:
    """GitHub is allowed. Any other host must be named."""
    host = urlsplit(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    allowed = {"github.com", *(allowlist or set())}
    if host not in allowed:
        raise WorkshopRefusedError(f"{host or 'that host'} is not an allowed git host")
    return host


def workspace_dir(root: Path, workspace_id: str) -> Path:
    """A workspace path that resolves inside the root."""
    if not workspace_id or "/" in workspace_id or ".." in workspace_id:
        raise WorkshopRefusedError("workspace id is not allowed")
    base = root.resolve()
    path = (base / workspace_id).resolve()
    if path != base and base not in path.parents:
        raise WorkshopRefusedError("workspace path leaves the root")
    return path
