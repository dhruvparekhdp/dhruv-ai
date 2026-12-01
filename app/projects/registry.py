"""Projects Jarvis can name. A missing deployment is unconfigured, not healthy."""

from __future__ import annotations

PROJECTS = ("jarvis", "crypto-engine", "nse-engine", "docai")


def status() -> list[dict[str, str]]:
    """Jarvis is this process. The other projects are not connected from here."""
    rows = [{"project": "jarvis", "status": "this-process"}]
    for name in PROJECTS:
        if name == "jarvis":
            continue
        rows.append({"project": name, "status": "unconfigured"})
    return rows
