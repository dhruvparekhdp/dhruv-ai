"""Fixture social adapters for instagram, linkedin, and x."""

from __future__ import annotations

import os
import uuid
from typing import Any

from app.social.base import SocialError, SocialMention, SocialPost, SocialUnavailable

_PLATFORMS = ("instagram", "linkedin", "x")


def fixture_enabled() -> bool:
    return os.environ.get("JARVIS_SOCIAL_FIXTURE", "").strip() in {"1", "true", "yes"}


def _seed(platform: str, handle: str) -> tuple[list[SocialPost], list[SocialMention]]:
    posts = [
        SocialPost(
            post_id=f"{platform}-post-1",
            platform=platform,
            handle=handle,
            text=f"[fixture] {platform} launch thread for @{handle}",
            published_at_ist="2026-12-08 09:00 IST",
        )
    ]
    mentions = [
        SocialMention(
            mention_id=f"{platform}-men-1",
            platform=platform,
            handle=handle,
            author="fan@example.com",
            text=f"Love the update from @{handle}",
            mentioned_at_ist="2026-12-08 12:00 IST",
        )
    ]
    return posts, mentions


class _FixtureAdapter:
    def __init__(self, platform: str, handle: str) -> None:
        if platform not in _PLATFORMS:
            raise SocialError(f"unsupported platform: {platform}")
        self.platform = platform
        self.handle = handle
        self._posts, self._mentions = _seed(platform, handle)
        self._published: list[dict[str, Any]] = []

    async def feed(self, *, limit: int = 20) -> list[SocialPost]:
        return self._posts[: max(1, min(limit, 50))]

    async def mentions(self, *, limit: int = 20) -> list[SocialMention]:
        return self._mentions[: max(1, min(limit, 50))]

    async def publish(self, *, body: str, content_hash: str, approved: bool = False) -> dict[str, Any]:
        if not content_hash.strip():
            raise SocialError("content_hash is required for social.publish")
        if not approved:
            return {
                "status": "needs_approval",
                "message": (
                    "social.publish is parked: human approval is required before anything "
                    "is posted to a social platform."
                ),
                "content_hash": content_hash,
            }
        post_id = f"{self.platform}-{uuid.uuid4().hex[:10]}"
        record = {
            "post_id": post_id,
            "platform": self.platform,
            "handle": self.handle,
            "body": body,
            "content_hash": content_hash,
        }
        self._published.append(record)
        self._posts.insert(
            0,
            SocialPost(
                post_id=post_id,
                platform=self.platform,
                handle=self.handle,
                text=body,
                published_at_ist="2026-12-08 13:00 IST",
            ),
        )
        return {"status": "published", "post": record}

    async def metrics(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "handle": self.handle,
            "followers": 1200,
            "impressions_7d": 3400,
            "source": "fixture",
        }


_adapters: dict[str, _FixtureAdapter] = {}


def adapter_for(platform: str, handle: str) -> _FixtureAdapter:
    if not fixture_enabled():
        raise SocialUnavailable(
            "social connectors are unavailable (set JARVIS_SOCIAL_FIXTURE=1 for fixture mode)."
        )
    key = f"{platform}:{handle}"
    if key not in _adapters:
        _adapters[key] = _FixtureAdapter(platform, handle)
    return _adapters[key]


def reset_fixtures() -> None:
    _adapters.clear()