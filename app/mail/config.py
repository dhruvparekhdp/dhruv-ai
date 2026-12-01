"""No mail account means no search and no send."""

from __future__ import annotations

import os


class MailUnconfiguredError(RuntimeError):
    """JARVIS_MAIL_URL is blank, so mail tools refuse."""


def configured() -> bool:
    return bool(os.environ.get("JARVIS_MAIL_URL", "").strip())


def require_configured() -> None:
    if not configured():
        raise MailUnconfiguredError("mail is not configured")
