# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`tk-scrapy` is a lightweight TikTok creator public profile batch collector with rate limiting, enrichment, and lead discovery. It reads a list of accounts and outputs follower counts, bios, tags, region inference, creator category, confidence scores, and contact info.

Two modes:
- **`run`** — batch-collect profiles from a CSV/TXT/XLSX input list
- **`discover`** — search DuckDuckGo/Bing for TikTok profiles by market/niche, then enrich and score them as leads

## Installation & Running

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
python -m playwright install chromium
```

### Run batch collection

```powershell
python -m tk_scrapy run --input creators.csv --output output/profiles.xlsx --config config.yaml
```

### Run discovery

```powershell
python -m tk_scrapy discover --output output/prospects.xlsx --config config.yaml --markets US=200,GB=200 --keyword "home decor" --max-search-pages 300 --deep-contact
```

### CLI entry point

Installed as `tk-scrapy` via `[project.scripts]` in `pyproject.toml`. Also runnable as `python -m tk_scrapy`.

### Tests

```powershell
python -m pytest
```

## Architecture

```
tk_scrapy/
  __init__.py          # __version__
  __main__.py          # python -m entry
  cli.py               # argparse CLI: "run" and "discover" subcommands
  config.py            # YAML config loading with deep-merge defaults
  models.py            # CrawlTarget + ProfileRecord dataclasses
  inputs.py            # Read CSV/TXT/XLSX -> list[CrawlTarget]
  public_client.py     # TikTokPublicProfileClient: Playwright-based browser scraper
  extractors.py        # Parse TikTok page JSON scripts (sigi_state, universal_data, generic) -> ProfileRecord
  region.py            # Region inference from profile fields, bio text, TLD, script detection
  classifier.py        # Multilingual keyword-based creator category classification
  contacts.py          # Extract emails, websites, Instagram, YouTube from bio text
  runner.py            # run_batch(): async concurrency loop with semaphore + checkpoint
  prospecting.py       # discover_leads(): search engine scraping -> candidate discovery -> enrichment + lead scoring
  storage.py           # SQLite checkpoint store + CSV/XLSX output writer
```

### Data flow (`run` mode)

1. `cli.py` parses args -> `config.py` loads YAML -> `runner.run_batch()`
2. `inputs.read_targets()` reads input file into `CrawlTarget[]`
3. `TikTokPublicProfileClient.fetch_profile()` uses Playwright chromium to load TikTok profile page, waits for `<script type="application/json">`, extracts JSON payloads
4. `extractors.parse_profile_from_scripts()` tries three parsers in priority order: `__universal_data_for_rehydration__`, `sigi_state`, generic user info
5. `runner._enrich_record()` chains: `region.infer_region()` -> `classifier.classify_creator()` -> `contacts.apply_contact_info()`
6. `storage.CheckpointStore` (SQLite) persists results for resume support
7. `storage.write_records()` outputs CSV/XLSX

### Data flow (`discover` mode)

1. `prospecting.build_queries()` combines markets x search terms x category terms
2. `_discover_candidates()` queries DuckDuckGo + Bing via httpx, extracts TikTok profile URLs
3. For each candidate: `TikTokPublicProfileClient.fetch_profile()` -> `_enrich_record()` -> `_score_lead()` -> `_passes_filter()`
4. Lead scoring (`_score_lead`): category (45%) + region (35%) + contact (12% email / 8% website) + status (10%)
5. Filters: status must be "ok", region_confidence >= 0.6, category in allowed set with confidence >= 0.35

### Key design decisions

- **Rate limiting**: Random delay between requests (configurable `min_delay_seconds`/`max_delay_seconds`), concurrency capped by semaphore (default 2)
- **Block detection**: Checks page text for captcha/verification markers; applies cooldown on block
- **Region confidence**: Direct profile field = 0.95, input hint = 0.7, text keyword = 0.62, bio_url TLD = 0.45, script detection = 0.38
- **Classification confidence**: Starts at 0.25 base + (score / 8), capped at 0.95; type_hint input bypasses to 0.92
- **No auth/captcha bypass**: Only uses public pages; does not attempt login or verification bypass

## Configuration

YAML config with sections:
- `crawler`: concurrency, delays, retries, timeout, headless, save_raw, user_agent
- `regions.*`: locale, timezone_id, accept_language, proxy (keyed by region like `us`, `gb`, `de`, etc.)
- `classification.min_category_confidence`: threshold for category assignment (default 0.35)

Config uses deep-merge with `DEFAULT_CONFIG` in `config.py`, so only overridden fields need to be in the YAML.

## Input format (CSV)

| Field | Purpose |
|---|---|
| `username` | TikTok username, `@name`, or full profile URL |
| `region_hint` | Known/target region (e.g., `US`, `JP`) |
| `type_hint` | Known creator type (e.g., `beauty`, `food`) |
| `proxy_region` | Config region key for browser context (e.g., `us`, `jp`) |

## Output fields

See README for full field list. Key enrichment fields added by the pipeline: `region_code`, `region_confidence`, `category`, `category_confidence`, `emails`, `websites`, `lead_score`, `lead_reason`.
