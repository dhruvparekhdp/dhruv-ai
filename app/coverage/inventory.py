"""Local routes are this process. Engine routes stay unconfigured."""

from __future__ import annotations


def coverage() -> dict[str, str]:
    return {
        "jarvis": "this-process",
        "crypto-engine": "unconfigured",
        "nse-engine": "unconfigured",
        "docai": "unconfigured",
        "key-management": "off",
    }
