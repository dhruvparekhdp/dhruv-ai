"""Ground draft replies against collected evidence (BRN-A2 pragmatic step)."""

from __future__ import annotations

import re

# Numbers with optional grouping commas and an optional trailing percent sign.
_NUMERIC_CLAIM = re.compile(
    r"\b\d{1,3}(?:,\d{2,3})+(?:\.\d+)?%?"
    r"|\b\d+(?:\.\d+)?%"
    r"|\b\d+(?:\.\d+)?\b"
)


def _variants(token: str) -> set[str]:
    base = token.strip().rstrip("%").replace(",", "")
    out: set[str] = {base, token.strip().lower()}
    if base.isdigit():
        out.add(f"{int(base):,}")
    if token.endswith("%"):
        out.add(base + "%")
    return {v for v in out if v}


def _in_evidence(token: str, evidence_text: str) -> bool:
    lowered = evidence_text.lower()
    for variant in _variants(token):
        if variant.lower() in lowered:
            return True
    return False


def verify(claim: str, sources: list[str]) -> dict[str, str]:
    """Substring check kept for existing tests and simple claim probes."""
    needle = claim.strip().lower()
    if not needle:
        return {"status": "unsupported", "detail": "the claim is empty"}
    haystack = "\n".join(sources).lower()
    if needle in haystack:
        return {"status": "supported"}
    return {"status": "unsupported", "detail": "the claim is not in the sources"}


def verify_draft(draft: str, evidence_texts: list[str]) -> dict[str, object]:
    """Flag numeric claims that do not appear in tool evidence; list them for removal."""
    evidence_blob = "\n".join(evidence_texts)
    unsupported: list[str] = []
    seen: set[str] = set()

    for match in _NUMERIC_CLAIM.finditer(draft):
        token = match.group(0)
        if token in seen:
            continue
        seen.add(token)
        if not evidence_texts or not _in_evidence(token, evidence_blob):
            unsupported.append(token)

    return {
        "checked": True,
        "removed": list(unsupported),
        "model_knowledge": [],
        "unsupported": list(unsupported),
    }


def strip_unsupported_numbers(draft: str, verification: dict[str, object]) -> str:
    """Remove unsupported numeric tokens from a draft (one pass, no rewrite loop)."""
    text = draft
    for token in verification.get("removed", []):
        if isinstance(token, str):
            text = text.replace(token, "")
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()