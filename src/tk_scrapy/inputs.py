from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .models import CrawlTarget


PROFILE_RE = re.compile(r"(?:^|/)@([^/?#\s]+)")


def normalize_username(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""

    match = PROFILE_RE.search(text)
    if match:
        text = match.group(1)
    elif text.startswith("http"):
        parsed = urlparse(text)
        parts = [part for part in parsed.path.split("/") if part]
        if parts and parts[0].startswith("@"):
            text = parts[0][1:]

    return text.strip().lstrip("@").strip()


def read_targets(path: str | Path, limit: int | None = None) -> list[CrawlTarget]:
    input_path = Path(path)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    suffix = input_path.suffix.lower()
    if suffix in {".csv", ".tsv"}:
        rows = _read_delimited(input_path, delimiter="\t" if suffix == ".tsv" else ",")
    elif suffix in {".xlsx", ".xls"}:
        rows = _read_excel(input_path)
    else:
        rows = _read_text(input_path)

    targets: list[CrawlTarget] = []
    seen: set[str] = set()
    for row in rows:
        username = normalize_username(row.get("username") or row.get("url") or row.get("profile_url") or row.get("handle"))
        if not username or username.lower() in seen:
            continue
        seen.add(username.lower())
        targets.append(
            CrawlTarget(
                username=username,
                source_url=str(row.get("url") or row.get("profile_url") or f"https://www.tiktok.com/@{username}"),
                region_hint=_clean_optional(row.get("region_hint") or row.get("region") or row.get("country")),
                type_hint=_clean_optional(row.get("type_hint") or row.get("category") or row.get("creator_type")),
                proxy_region=_clean_optional(row.get("proxy_region") or row.get("region_key")) or "default",
                original_row=row,
            )
        )
        if limit and len(targets) >= limit:
            break
    return targets


def _read_delimited(path: Path, delimiter: str) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        if not reader.fieldnames:
            return []
        return [dict(row) for row in reader]


def _read_excel(path: Path) -> list[dict[str, Any]]:
    try:
        import pandas as pd
    except ImportError as exc:
        raise RuntimeError("pandas and openpyxl are required for Excel input.") from exc

    frame = pd.read_excel(path)
    return frame.fillna("").to_dict(orient="records")


def _read_text(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            rows.append({"username": text})
    return rows


def _clean_optional(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
