from __future__ import annotations

import argparse
import asyncio

from .config import load_config
from .prospecting import discover_leads, parse_market_quotas
from .runner import run_batch


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tk-scrapy",
        description="Batch collect TikTok creator public profile data.",
    )
    subparsers = parser.add_subparsers(dest="command")

    run = subparsers.add_parser("run", help="Run a batch profile collection job.")
    run.add_argument("--input", "-i", required=True, help="CSV/TXT/XLSX input file.")
    run.add_argument("--output", "-o", default="output/profiles.xlsx", help="Output CSV/XLSX file.")
    run.add_argument("--config", "-c", default="config.example.yaml", help="YAML config file.")
    run.add_argument("--concurrency", type=int, default=None, help="Concurrent accounts.")
    run.add_argument("--max", type=int, default=None, help="Limit number of accounts.")
    run.add_argument("--checkpoint", default=None, help="SQLite checkpoint path.")
    run.add_argument("--resume", dest="resume", action="store_true", default=True, help="Skip successful checkpoint rows.")
    run.add_argument("--no-resume", dest="resume", action="store_false", help="Ignore checkpoint cache.")
    run.add_argument("--headful", action="store_true", help="Show browser window in public mode.")

    discover = subparsers.add_parser("discover", help="Discover TikTok creator leads by market and niche.")
    discover.add_argument("--output", "-o", default="output/prospects.xlsx", help="Output CSV/XLSX file.")
    discover.add_argument("--config", "-c", default="config.example.yaml", help="YAML config file.")
    discover.add_argument(
        "--markets",
        default="US=200,GB=200,DE=200,FR=200,ES=200",
        help="Country quotas, for example US=200,GB=200,DE=200,FR=200,ES=200.",
    )
    discover.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Extra product/niche keyword. Can be repeated.",
    )
    discover.add_argument("--max-search-pages", type=int, default=300, help="Number of discovery search pages.")
    discover.add_argument("--search-delay", type=float, default=1.5, help="Delay between search requests.")
    discover.add_argument("--stop-after-empty-searches", type=int, default=25, help="Stop early when search providers keep returning no profile URLs.")
    discover.add_argument("--deep-contact", action="store_true", help="Fetch public bio websites to find public emails.")
    discover.add_argument("--headful", action="store_true", help="Show browser window while collecting profiles.")

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command not in {"run", "discover"}:
        parser.print_help()
        return

    config = load_config(args.config)
    if getattr(args, "headful", False):
        config.setdefault("crawler", {})["headless"] = False

    if args.command == "run":
        asyncio.run(
            run_batch(
                input_path=args.input,
                output_path=args.output,
                config=config,
                concurrency=args.concurrency,
                limit=args.max,
                resume=args.resume,
                checkpoint_path=args.checkpoint,
            )
        )
        return

    quotas = parse_market_quotas(args.markets)
    asyncio.run(
        discover_leads(
            output_path=args.output,
            config=config,
            quotas=quotas,
            extra_keywords=args.keyword,
            max_search_pages=args.max_search_pages,
            search_delay_seconds=args.search_delay,
            deep_contact=args.deep_contact,
            stop_after_empty_searches=args.stop_after_empty_searches,
        )
    )
