from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import ProfileRecord


class CheckpointStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                username TEXT PRIMARY KEY,
                row_json TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def get_success(self, username: str) -> ProfileRecord | None:
        cursor = self.connection.execute(
            "SELECT row_json, raw_json FROM profiles WHERE lower(username) = lower(?) AND status = 'ok'",
            (username,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        row_data = json.loads(row[0])
        raw_data = json.loads(row[1])
        return _record_from_row(row_data, raw_data)

    def upsert(self, record: ProfileRecord) -> None:
        self.connection.execute(
            """
            INSERT INTO profiles (username, row_json, raw_json, status, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                row_json = excluded.row_json,
                raw_json = excluded.raw_json,
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (
                record.username,
                json.dumps(record.to_row(), ensure_ascii=False),
                json.dumps(record.raw, ensure_ascii=False, default=str),
                record.status,
                record.fetched_at,
            ),
        )
        self.connection.commit()


def write_records(records: list[ProfileRecord], output: str | Path) -> None:
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [record.to_row() for record in records]

    if output_path.suffix.lower() in {".xlsx", ".xls"}:
        try:
            import pandas as pd
        except ImportError as exc:
            raise RuntimeError("pandas and openpyxl are required for Excel output.") from exc
        # Merge with existing records to support resume/append
        if output_path.exists():
            try:
                existing = pd.read_excel(output_path)
                existing_keys = {r.get("username", "").lower() for _, r in existing.iterrows()}
                new_rows = [r for r in rows if r.get("username", "").lower() not in existing_keys]
                rows = list(existing.to_dict("records")) + new_rows
            except Exception:
                pass
        pd.DataFrame(rows).to_excel(output_path, index=False)
        return

    fieldnames = list(rows[0].keys()) if rows else list(ProfileRecord(username="").to_row().keys())
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_raw_record(record: ProfileRecord, raw_dir: str | Path) -> None:
    if not record.raw:
        return
    path = Path(raw_dir)
    path.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(char if char.isalnum() or char in {"_", "-"} else "_" for char in record.username)
    with (path / f"{safe_name}.json").open("w", encoding="utf-8") as handle:
        json.dump(record.raw, handle, ensure_ascii=False, indent=2, default=str)


def _record_from_row(row: dict[str, Any], raw: dict[str, Any]) -> ProfileRecord:
    record = ProfileRecord(
        username=row.get("username", ""),
        profile_url=row.get("profile_url", ""),
        display_name=row.get("display_name", ""),
        user_id=row.get("user_id", ""),
        sec_uid=row.get("sec_uid", ""),
        follower_count=_as_optional_int(row.get("follower_count")),
        following_count=_as_optional_int(row.get("following_count")),
        likes_count=_as_optional_int(row.get("likes_count")),
        video_count=_as_optional_int(row.get("video_count")),
        bio=row.get("bio", ""),
        bio_url=row.get("bio_url", ""),
        avatar_url=row.get("avatar_url", ""),
        is_verified=row.get("is_verified"),
        tags=[tag for tag in str(row.get("tags", "")).split(",") if tag],
        region_code=row.get("region_code", ""),
        region_name=row.get("region_name", ""),
        region_confidence=float(row.get("region_confidence") or 0),
        region_source=row.get("region_source", ""),
        category=row.get("category", "unknown"),
        category_confidence=float(row.get("category_confidence") or 0),
        category_sources=[item for item in str(row.get("category_sources", "")).split(",") if item],
        emails=[item for item in str(row.get("emails", "")).split(",") if item],
        websites=[item for item in str(row.get("websites", "")).split(",") if item],
        instagram=row.get("instagram", ""),
        youtube=row.get("youtube", ""),
        contact_source=row.get("contact_source", ""),
        target_market=row.get("target_market", ""),
        lead_score=float(row.get("lead_score") or 0),
        lead_reason=row.get("lead_reason", ""),
        status=row.get("status", "ok"),
        error=row.get("error", ""),
        source=row.get("source", "checkpoint"),
        fetched_at=row.get("fetched_at", ""),
        raw=raw,
    )
    return record


def _as_optional_int(value: Any) -> int | None:
    if value in {None, ""}:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
