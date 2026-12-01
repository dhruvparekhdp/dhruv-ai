"""A research job is refused until a worker advertises the capability."""

from __future__ import annotations


class ResearchRefusedError(RuntimeError):
    """No connected node can run this job."""


def enqueue(*, kind: str, node_connected: bool) -> dict[str, str]:
    if not node_connected:
        raise ResearchRefusedError(f"{kind} needs a connected research node")
    return {"kind": kind, "status": "queued"}
