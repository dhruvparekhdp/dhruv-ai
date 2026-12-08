"""Pick the active mail backend."""

from __future__ import annotations

from app.mail.base import MailAdapter, MailError
from app.mail.config import MailUnconfiguredError, configured
from app.mail.fixture import fixture_enabled, get_fixture_mailbox


def get_mail_adapter() -> MailAdapter:
    if fixture_enabled():
        return get_fixture_mailbox()
    if configured():
        raise MailError(
            "mail is configured but the live adapter is not implemented in this sprint; "
            "set JARVIS_MAIL_FIXTURE=1 for fixture mode."
        )
    raise MailUnconfiguredError("mail is not configured (set JARVIS_MAIL_URL or JARVIS_MAIL_FIXTURE=1)")