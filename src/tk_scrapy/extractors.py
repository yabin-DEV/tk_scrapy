from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from typing import Any, Iterable

from .models import ProfileRecord


HASHTAG_RE = re.compile(r"(?<![\w&])#([\w\u0080-\uffff][\w\u0080-\uffff._-]*)", re.UNICODE)
SCRIPT_RE = re.compile(
    r"<script[^>]+(?:id=[\"'](?P<id>[^\"']+)[\"'][^>]*)?[^>]*type=[\"']application/json[\"'][^>]*>(?P<text>.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(slots=True)
class ParsedProfile:
    record: ProfileRecord
    raw_payload: dict[str, Any]


def extract_json_scripts_from_html(page_html: str) -> list[dict[str, str]]:
    scripts: list[dict[str, str]] = []
    for match in SCRIPT_RE.finditer(page_html):
        scripts.append(
            {
                "id": match.group("id") or "",
                "text": html.unescape(match.group("text") or ""),
            }
        )
    return scripts


def extract_hashtags(*texts: str | None) -> list[str]:
    tags: list[str] = []
    seen: set[str] = set()
    for text in texts:
        if not text:
            continue
        for match in HASHTAG_RE.finditer(text):
            tag = match.group(1).strip("._-").lower()
            if tag and tag not in seen:
                seen.add(tag)
                tags.append(tag)
    return tags


def parse_profile_from_scripts(scripts: list[dict[str, str]], username: str) -> ParsedProfile | None:
    for script in _prioritize_scripts(scripts):
        text = (script.get("text") or "").strip()
        if not text or len(text) < 2:
            continue
        try:
            payload = json.loads(html.unescape(text))
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue

        record = parse_profile_payload(payload, username)
        if record:
            return ParsedProfile(record=record, raw_payload=payload)
    return None


def parse_profile_payload(payload: dict[str, Any], username: str) -> ProfileRecord | None:
    record = _parse_sigi_state(payload, username)
    if record:
        return record
    record = _parse_universal_data(payload, username)
    if record:
        return record
    return _parse_generic_user_info(payload, username)


def _prioritize_scripts(scripts: list[dict[str, str]]) -> list[dict[str, str]]:
    def priority(script: dict[str, str]) -> int:
        script_id = (script.get("id") or "").lower()
        if "__universal_data_for_rehydration__" in script_id:
            return 0
        if "sigi_state" in script_id:
            return 1
        return 2

    return sorted(scripts, key=priority)


def _parse_sigi_state(payload: dict[str, Any], username: str) -> ProfileRecord | None:
    module = payload.get("UserModule")
    if not isinstance(module, dict):
        return None

    users = module.get("users") or {}
    stats_map = module.get("stats") or {}
    if not isinstance(users, dict):
        return None

    for key, user in users.items():
        if not isinstance(user, dict) or not _user_matches(user, username):
            continue
        stats = {}
        if isinstance(stats_map, dict):
            stats = stats_map.get(key) or stats_map.get(str(user.get("id"))) or stats_map.get(user.get("uniqueId")) or {}
        return _build_record(user, stats if isinstance(stats, dict) else {}, username, "public_sigi")
    return None


def _parse_universal_data(payload: dict[str, Any], username: str) -> ProfileRecord | None:
    scope = payload.get("__DEFAULT_SCOPE__")
    candidates: list[Any] = []
    if isinstance(scope, dict):
        for key, value in scope.items():
            if "user" in str(key).lower():
                candidates.append(value)
    candidates.append(payload)

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        user_info = candidate.get("userInfo")
        if isinstance(user_info, dict):
            record = _record_from_user_info(user_info, username, "public_universal")
            if record:
                return record

    for node in _iter_dicts(payload):
        user_info = node.get("userInfo")
        if isinstance(user_info, dict):
            record = _record_from_user_info(user_info, username, "public_universal")
            if record:
                return record
    return None


def _parse_generic_user_info(payload: dict[str, Any], username: str) -> ProfileRecord | None:
    for node in _iter_dicts(payload):
        if not _looks_like_user(node) or not _user_matches(node, username):
            continue
        return _build_record(node, {}, username, "public_generic")
    return None


def _record_from_user_info(user_info: dict[str, Any], username: str, source: str) -> ProfileRecord | None:
    user = user_info.get("user") or user_info.get("userInfo") or {}
    stats = user_info.get("stats") or user_info.get("statsV2") or user_info.get("userStats") or {}
    if isinstance(user, dict) and _user_matches(user, username):
        return _build_record(user, stats if isinstance(stats, dict) else {}, username, source)
    return None


def _build_record(user: dict[str, Any], stats: dict[str, Any], username: str, source: str) -> ProfileRecord:
    unique_id = _pick_str(user, "uniqueId", "unique_id", "username", "handle") or username
    bio = _pick_str(user, "signature", "bio", "bioDescription", "bio_description", "description")
    bio_url = _extract_bio_url(user)
    tags = extract_hashtags(bio)

    record = ProfileRecord(
        username=unique_id,
        profile_url=f"https://www.tiktok.com/@{unique_id}",
        display_name=_pick_str(user, "nickname", "displayName", "display_name", "nickName"),
        user_id=_pick_str(user, "id", "uid", "userId", "user_id"),
        sec_uid=_pick_str(user, "secUid", "sec_uid"),
        follower_count=_pick_int(stats, "followerCount", "follower_count", "followers", "fans"),
        following_count=_pick_int(stats, "followingCount", "following_count", "following"),
        likes_count=_pick_int(stats, "heartCount", "heart", "likeCount", "likes", "likes_count"),
        video_count=_pick_int(stats, "videoCount", "video_count", "videos"),
        bio=bio,
        bio_url=bio_url,
        avatar_url=_pick_str(user, "avatarLarger", "avatarMedium", "avatarThumb", "avatarUrl", "avatar_url"),
        is_verified=_pick_bool(user, "verified", "isVerified", "is_verified"),
        tags=tags,
        source=source,
        raw={"user": user, "stats": stats},
    )

    direct_region = _pick_str(user, "region", "country", "accountRegion", "authorRegion", "regionCode")
    if direct_region:
        record.raw["direct_region"] = direct_region
    return record


def merge_public_signals(primary: ProfileRecord, public: ProfileRecord) -> ProfileRecord:
    if public.tags:
        merged = list(dict.fromkeys([*primary.tags, *public.tags]))
        primary.tags = merged
    if not primary.bio and public.bio:
        primary.bio = public.bio
    if not primary.bio_url and public.bio_url:
        primary.bio_url = public.bio_url
    if not primary.avatar_url and public.avatar_url:
        primary.avatar_url = public.avatar_url
    if "direct_region" in public.raw and "direct_region" not in primary.raw:
        primary.raw["direct_region"] = public.raw["direct_region"]
    primary.raw["public_enrichment"] = public.raw
    return primary


def _iter_dicts(value: Any) -> Iterable[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _iter_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _iter_dicts(child)


def _looks_like_user(node: dict[str, Any]) -> bool:
    return any(key in node for key in ("uniqueId", "unique_id", "nickname", "signature")) and any(
        key in node for key in ("id", "uid", "secUid", "userId")
    )


def _user_matches(user: dict[str, Any], username: str) -> bool:
    wanted = username.lower().lstrip("@")
    for key in ("uniqueId", "unique_id", "username", "handle"):
        value = str(user.get(key) or "").lower().lstrip("@")
        if value == wanted:
            return True
    return False


def _pick_str(mapping: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = mapping.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return ""


def _pick_bool(mapping: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        value = mapping.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.lower() in {"true", "false"}:
            return value.lower() == "true"
    return None


def _pick_int(mapping: dict[str, Any], *keys: str) -> int | None:
    for key in keys:
        value = mapping.get(key)
        parsed = _to_int(value)
        if parsed is not None:
            return parsed
    return None


def _to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = str(value).strip().replace(",", "")
    if text.isdigit():
        return int(text)
    return None


def _extract_bio_url(user: dict[str, Any]) -> str:
    for key in ("bioLink", "bioUrl", "bio_url", "link"):
        value = user.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            url = _pick_str(value, "link", "url", "value")
            if url:
                return url
    return ""
