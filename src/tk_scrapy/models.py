from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(slots=True)
class CrawlTarget:
    username: str
    source_url: str | None = None
    region_hint: str | None = None
    type_hint: str | None = None
    proxy_region: str = "default"
    original_row: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ProfileRecord:
    username: str
    profile_url: str = ""
    display_name: str = ""
    user_id: str = ""
    sec_uid: str = ""
    follower_count: int | None = None
    following_count: int | None = None
    likes_count: int | None = None
    video_count: int | None = None
    bio: str = ""
    bio_url: str = ""
    avatar_url: str = ""
    is_verified: bool | None = None
    tags: list[str] = field(default_factory=list)
    region_code: str = ""
    region_name: str = ""
    region_confidence: float = 0.0
    region_source: str = ""
    category: str = "unknown"
    category_confidence: float = 0.0
    category_sources: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    websites: list[str] = field(default_factory=list)
    instagram: str = ""
    youtube: str = ""
    contact_source: str = ""
    target_market: str = ""
    lead_score: float = 0.0
    lead_reason: str = ""
    status: str = "ok"
    error: str = ""
    source: str = "unknown"
    fetched_at: str = field(default_factory=utc_now_iso)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def to_row(self) -> dict[str, Any]:
        return {
            "username": self.username,
            "profile_url": self.profile_url or f"https://www.tiktok.com/@{self.username}",
            "display_name": self.display_name,
            "user_id": self.user_id,
            "sec_uid": self.sec_uid,
            "follower_count": self.follower_count,
            "following_count": self.following_count,
            "likes_count": self.likes_count,
            "video_count": self.video_count,
            "bio": self.bio,
            "bio_url": self.bio_url,
            "avatar_url": self.avatar_url,
            "is_verified": self.is_verified,
            "tags": ",".join(self.tags),
            "region_code": self.region_code,
            "region_name": self.region_name,
            "region_confidence": round(self.region_confidence, 3),
            "region_source": self.region_source,
            "category": self.category,
            "category_confidence": round(self.category_confidence, 3),
            "category_sources": ",".join(self.category_sources),
            "emails": ",".join(self.emails),
            "websites": ",".join(self.websites),
            "instagram": self.instagram,
            "youtube": self.youtube,
            "contact_source": self.contact_source,
            "target_market": self.target_market,
            "lead_score": round(self.lead_score, 3),
            "lead_reason": self.lead_reason,
            "status": self.status,
            "error": self.error,
            "source": self.source,
            "fetched_at": self.fetched_at,
        }

    @classmethod
    def failed(cls, target: CrawlTarget, status: str, error: str, source: str) -> "ProfileRecord":
        return cls(
            username=target.username,
            profile_url=target.source_url or f"https://www.tiktok.com/@{target.username}",
            status=status,
            error=error,
            source=source,
        )
