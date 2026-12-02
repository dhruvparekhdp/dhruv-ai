"""Strip secrets out of log text.

The filter is deliberately pattern-based and conservative: it redacts values
that are labeled as credentials, bearer tokens, and one-time codes. It does
not try to guess that a bare number is a TOTP, because task counts and ports
are numbers too.
"""

from __future__ import annotations

import os
import re

REDACTED = "[REDACTED]"

# Bearer first. An `Authorization: Bearer <secret>` line would otherwise have
# its value parsed as the single word "Bearer", leaving the secret in place.
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]{6,}")
_BOT = re.compile(r"bot\d+:[A-Za-z0-9_-]{8,}")
_DB = re.compile(r"(?i)\bpostgres(?:ql)?://[^:\s/]+:[^@\s/]+@")
_CONFIGURED = (
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "SEARCH_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "OCR_API_TOKEN",
)

_LABELED = re.compile(
    r"""(?ix)
    (?P<label>
        ["']?
        \b(?:
            authorization
            | password
            | passwd
            | pwd
            | secret
            | token
            | api[_-]?key
            | access[_-]?key
            | refresh[_-]?token
            | totp(?:[_-]?(?:secret|seed|key|code))?
            | otp
            | 2fa
        )
        \b
        ["']?
    )
    (?P<sep>\s*[:=]\s*)
    (?P<quote>["']?)
    (?P<value>[^\s"',}]+)
    """
)


def redact(text: str) -> str:
    """Return `text` with credential values replaced by `[REDACTED]`."""
    cleaned = _BEARER.sub(f"Bearer {REDACTED}", text)
    cleaned = _BOT.sub(f"bot{REDACTED}", cleaned)
    cleaned = _DB.sub(f"postgresql://{REDACTED}@", cleaned)

    def _replace(match: re.Match[str]) -> str:
        return f"{match.group('label')}{match.group('sep')}{match.group('quote')}{REDACTED}"

    cleaned = _LABELED.sub(_replace, cleaned)
    for name in _CONFIGURED:
        value = os.environ.get(name, "")
        if len(value) >= 12 and value in cleaned:
            cleaned = cleaned.replace(value, REDACTED)
    return cleaned
