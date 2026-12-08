"""Mail adapter contract. Live IMAP/SMTP lands in a later sprint."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class MailError(RuntimeError):
    """Expected mail failure."""


class MailNeedsApproval(MailError):
    """Outbound send must park for human approval (fixture and live)."""


@dataclass(frozen=True)
class MailMessageSummary:
    message_id: str
    folder: str
    sender: str
    subject: str
    date_ist: str
    flags: list[str]
    has_attachments: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "folder": self.folder,
            "from": self.sender,
            "subject": self.subject,
            "date_ist": self.date_ist,
            "flags": list(self.flags),
            "has_attachments": self.has_attachments,
        }


@dataclass(frozen=True)
class MailMessageBody:
    message_id: str
    sender: str
    subject: str
    date_ist: str
    body_text: str
    attachments: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        return {
            "message_id": self.message_id,
            "from": self.sender,
            "subject": self.subject,
            "date_ist": self.date_ist,
            "body_text": self.body_text,
            "attachments": list(self.attachments),
        }


@dataclass(frozen=True)
class MailDraftRecord:
    draft_id: str
    account_id: str
    to: list[str]
    subject: str
    body: str
    status: str
    source_message_ids: list[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "draft_id": self.draft_id,
            "account_id": self.account_id,
            "to": list(self.to),
            "subject": self.subject,
            "body": self.body,
            "status": self.status,
            "source_message_ids": list(self.source_message_ids),
        }


class MailAdapter(Protocol):
    """Search and read are READ; send always needs approval at the tool boundary."""

    async def search(
        self,
        *,
        query: str = "",
        folder: str = "INBOX",
        limit: int = 20,
    ) -> list[MailMessageSummary]: ...

    async def read(self, message_id: str) -> MailMessageBody: ...

    async def draft(
        self,
        *,
        account_id: str,
        to: list[str],
        subject: str,
        body: str,
        source_message_ids: list[str] | None = None,
    ) -> MailDraftRecord: ...

    async def send(
        self,
        *,
        draft_id: str | None = None,
        to: list[str] | None = None,
        subject: str = "",
        body: str = "",
        approved: bool = False,
    ) -> dict[str, Any]: ...