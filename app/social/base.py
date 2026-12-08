"""Social platform adapter contract (fixture-backed in CI)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class SocialError(RuntimeError):
    """Expected social connector failure."""


class SocialUnavailable(SocialError):
    """No adapter or account — report honestly, never fabricate posts."""


@dataclass(frozen=True)
class SocialPost:
    post_id: str
    platform: str
    handle: str
    text: str
    published_at_ist: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "post_id": self.post_id,
            "platform": self.platform,
            "handle": self.handle,
            "text": self.text,
            "published_at_ist": self.published_at_ist,
        }


@dataclass(frozen=True)
class SocialMention:
    mention_id: str
    platform: str
    handle: str
    author: str
    text: str
    mentioned_at_ist: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "mention_id": self.mention_id,
            "platform": self.platform,
            "handle": self.handle,
            "author": self.author,
            "text": self.text,
            "mentioned_at_ist": self.mentioned_at_ist,
        }


class SocialAdapter(Protocol):
    platform: str

    async def feed(self, *, limit: int = 20) -> list[SocialPost]: ...

    async def mentions(self, *, limit: int = 20) -> list[SocialMention]: ...

    async def publish(self, *, body: str, content_hash: str, approved: bool = False) -> dict[str, Any]: ...

    async def metrics(self) -> dict[str, Any]: ...