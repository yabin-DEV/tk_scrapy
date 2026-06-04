from __future__ import annotations

import re
from html import unescape
from typing import Any
from urllib.parse import urlparse


EMAIL_RE = re.compile(r"(?<![\w.+-])([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})(?![\w.-])", re.IGNORECASE)
URL_RE = re.compile(r"(?P<url>https?://[^\s<>'\"]+|(?:www\.)[^\s<>'\"]+\.[a-z]{2,}[^\s<>'\"]*)", re.IGNORECASE)
INSTAGRAM_RE = re.compile(r"(?:instagram\.com/|ig[:\s@]+)([A-Za-z0-9._]{2,30})", re.IGNORECASE)
YOUTUBE_RE = re.compile(r"(?:youtube\.com/(?:@|channel/|c/)|youtu\.be/)([A-Za-z0-9._-]{2,80})", re.IGNORECASE)

BLOCKED_EMAIL_DOMAINS = {
    "example.com",
    "email.com",
    "domain.com",
    "test.com",
}


def extract_contact_info(*texts: str | None) -> dict[str, Any]:
    combined = "\n".join(text or "" for text in texts)
    emails = _unique(_clean_email(match.group(1)) for match in EMAIL_RE.finditer(combined))
    emails = [email for email in emails if email and email.split("@", 1)[1].lower() not in BLOCKED_EMAIL_DOMAINS]

    websites = _unique(_normalize_url(match.group("url")) for match in URL_RE.finditer(combined))
    instagram = _first_valid_handle(INSTAGRAM_RE.findall(combined))
    youtube = _first_valid_handle(YOUTUBE_RE.findall(combined))

    source_parts: list[str] = []
    if emails:
        source_parts.append("email_in_public_text")
    if websites:
        source_parts.append("website_in_public_text")
    if instagram:
        source_parts.append("instagram_in_public_text")
    if youtube:
        source_parts.append("youtube_in_public_text")

    return {
        "emails": emails,
        "websites": websites,
        "instagram": instagram,
        "youtube": youtube,
        "contact_source": ",".join(source_parts),
    }


def apply_contact_info(record, *texts: str | None) -> None:
    info = extract_contact_info(record.bio, record.bio_url, *texts)
    record.emails = info["emails"]
    record.websites = list(dict.fromkeys([*(record.websites or []), *info["websites"]]))
    if record.bio_url:
        record.websites = list(dict.fromkeys([record.bio_url, *record.websites]))
    record.instagram = info["instagram"]
    record.youtube = info["youtube"]
    record.contact_source = info["contact_source"]


def strip_html_text(html: str) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(re.sub(r"\s+", " ", text)).strip()


def _clean_email(email: str) -> str:
    return email.strip(".,;:()[]{}<>").lower()


def _normalize_url(url: str) -> str:
    value = url.strip(".,;:()[]{}<>")
    if value.lower().startswith("www."):
        value = f"https://{value}"
    parsed = urlparse(value)
    if not parsed.netloc:
        return ""
    return value


def _first_valid_handle(handles: list[str]) -> str:
    for handle in handles:
        cleaned = handle.strip(".,;:()[]{}<>/@")
        if cleaned and cleaned.lower() not in {"reel", "p", "tv", "watch"}:
            return cleaned
    return ""


def _unique(values) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if not value:
            continue
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result
