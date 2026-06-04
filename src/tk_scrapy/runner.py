from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from .classifier import classify_creator
from .config import crawler_settings
from .contacts import apply_contact_info
from .inputs import read_targets
from .models import CrawlTarget, ProfileRecord
from .public_client import TikTokPublicProfileClient
from .region import infer_region
from .storage import CheckpointStore, write_raw_record, write_records


async def run_batch(
    input_path: str,
    output_path: str,
    config: dict[str, Any],
    concurrency: int | None = None,
    limit: int | None = None,
    resume: bool = True,
    checkpoint_path: str | None = None,
) -> list[ProfileRecord]:
    settings = crawler_settings(config)
    selected_concurrency = int(concurrency or settings.get("concurrency", 2))
    targets = read_targets(input_path, limit=limit)
    if not targets:
        raise ValueError("No valid targets found in input file.")

    output = Path(output_path)
    checkpoint = CheckpointStore(checkpoint_path or output.with_suffix(".sqlite"))
    records: list[ProfileRecord] = []
    public_client = TikTokPublicProfileClient(config)

    try:
        await public_client.__aenter__()

        semaphore = asyncio.Semaphore(max(1, selected_concurrency))
        total = len(targets)

        async def worker(index: int, target: CrawlTarget) -> ProfileRecord:
            async with semaphore:
                cached = checkpoint.get_success(target.username) if resume else None
                if cached:
                    print(f"[{index}/{total}] {target.username}: cached")
                    return cached

                record = await public_client.fetch_profile(target)
                _enrich_record(record, target, config)
                checkpoint.upsert(record)
                if settings.get("save_raw", True):
                    write_raw_record(record, output.parent / "raw")

                status = record.status
                followers = record.follower_count if record.follower_count is not None else ""
                print(f"[{index}/{total}] {target.username}: {status} followers={followers} region={record.region_code}")
                return record

        tasks = [worker(index, target) for index, target in enumerate(targets, start=1)]
        records = await asyncio.gather(*tasks)
        write_records(records, output)
        return records
    finally:
        await public_client.__aexit__(None, None, None)
        checkpoint.close()


def _enrich_record(record: ProfileRecord, target: CrawlTarget, config: dict[str, Any]) -> None:
    direct_region = record.raw.get("direct_region")
    region_code, region_name, confidence, source = infer_region(
        direct_region=direct_region,
        input_hint=target.region_hint,
        bio=record.bio,
        display_name=record.display_name,
        bio_url=record.bio_url,
    )
    record.region_code = region_code
    record.region_name = region_name
    record.region_confidence = confidence
    record.region_source = source

    min_confidence = float(config.get("classification", {}).get("min_category_confidence", 0.35))
    category, category_confidence, category_sources = classify_creator(
        bio=record.bio,
        tags=record.tags,
        display_name=record.display_name,
        type_hint=target.type_hint,
        min_confidence=min_confidence,
    )
    record.category = category
    record.category_confidence = category_confidence
    record.category_sources = category_sources
    record.target_market = record.region_code or (target.region_hint or "")
    apply_contact_info(record)

    if not record.profile_url:
        record.profile_url = target.source_url or f"https://www.tiktok.com/@{target.username}"
