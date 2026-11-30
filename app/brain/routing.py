"""Local-first route choice. One deliberate external escalation, then failover."""

from __future__ import annotations

EXTERNAL = frozenset({"GROQ", "GEMINI"})


def max_external_calls(mode: str) -> int | None:
    """How many external providers a mode may call.

    None means the existing fast-path failover chain. Research may escalate
    once. Local may not leave the machine. A failed external call may fail
    over once; that is outage handling, not a second escalation.
    """
    if mode == "local":
        return 0
    if mode == "research":
        return 1
    return None


def escalation_count(provider: str) -> int:
    return 1 if provider in EXTERNAL else 0


def route_name(*, provider: str, mode: str, deterministic: bool) -> str:
    if deterministic:
        return "deterministic"
    if mode == "local" or provider in {"OLLAMA", "ECHO"}:
        return "local" if provider != "ECHO" else "echo"
    if provider in EXTERNAL:
        return "external"
    return "local"
