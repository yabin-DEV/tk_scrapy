from __future__ import annotations

import asyncio
import random
from typing import Any

from .config import crawler_settings, region_settings
from .extractors import parse_profile_from_scripts
from .models import CrawlTarget, ProfileRecord


BLOCK_MARKERS = (
    "captcha",
    "verify to continue",
    "security check",
    "too many requests",
    "suspicious",
)

NOT_FOUND_MARKERS = (
    "couldn't find this account",
    "could not find this account",
    "user not found",
)


class TikTokPublicProfileClient:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.settings = crawler_settings(config)
        self.playwright = None
        self.browser = None
        self.contexts: dict[str, Any] = {}

    async def __aenter__(self) -> "TikTokPublicProfileClient":
        from playwright.async_api import async_playwright

        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=bool(self.settings.get("headless", True)))
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        for context in self.contexts.values():
            await context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    async def fetch_profile(self, target: CrawlTarget) -> ProfileRecord:
        min_delay = float(self.settings.get("min_delay_seconds", 0))
        max_delay = float(self.settings.get("max_delay_seconds", min_delay))
        if max_delay > 0:
            await asyncio.sleep(random.uniform(min_delay, max(max_delay, min_delay)))

        attempts = max(1, int(self.settings.get("retries", 1)))
        last_error = ""
        for attempt in range(1, attempts + 1):
            page = None
            try:
                context = await self._context_for_region(target.proxy_region)
                page = await context.new_page()
                page.set_default_timeout(int(self.settings.get("navigation_timeout_ms", 45000)))
                profile_url = target.source_url or f"https://www.tiktok.com/@{target.username}"
                await page.goto(profile_url, wait_until="domcontentloaded")
                await self._soft_wait_for_json(page)

                body_text = await self._safe_body_text(page)
                lowered = body_text.lower()
                if any(marker in lowered for marker in BLOCK_MARKERS):
                    cooldown = float(self.settings.get("blocked_cooldown_seconds", 0) or 0)
                    if cooldown > 0:
                        await asyncio.sleep(cooldown)
                    return ProfileRecord.failed(target, "blocked", "Blocked by verification or rate-limit page.", "public_page")
                if any(marker in lowered for marker in NOT_FOUND_MARKERS):
                    return ProfileRecord.failed(target, "not_found", "Profile not found.", "public_page")

                scripts = await page.evaluate(
                    """() => Array.from(document.querySelectorAll('script[type="application/json"]'))
                        .map((script) => ({ id: script.id || "", text: script.textContent || "" }))"""
                )
                parsed = parse_profile_from_scripts(scripts, target.username)
                if parsed:
                    parsed.record.source = parsed.record.source or "public_page"
                    parsed.record.raw["page_url"] = page.url
                    parsed.record.raw["payload"] = parsed.raw_payload if self.settings.get("save_raw", True) else {}
                    return parsed.record

                meta_record = await self._record_from_meta(page, target)
                if meta_record:
                    return meta_record

                last_error = "No profile JSON found on page."
            except Exception as exc:
                last_error = f"Attempt {attempt}/{attempts}: {type(exc).__name__}: {exc}"
                if attempt < attempts:
                    await asyncio.sleep(min(30, 2**attempt + random.random()))
            finally:
                if page:
                    await page.close()

        return ProfileRecord.failed(target, "error", last_error, "public_page")

    async def _context_for_region(self, region_key: str | None):
        key = region_key or "default"
        if key in self.contexts:
            return self.contexts[key]

        settings = region_settings(self.config, key)
        headers = {}
        accept_language = settings.get("accept_language")
        if accept_language:
            headers["Accept-Language"] = accept_language

        context_options: dict[str, Any] = {
            "locale": settings.get("locale", "en-US"),
            "timezone_id": settings.get("timezone_id", "America/New_York"),
            "extra_http_headers": headers,
            "viewport": {"width": 1365, "height": 900},
        }
        user_agent = self.settings.get("user_agent")
        if user_agent:
            context_options["user_agent"] = user_agent

        proxy_server = settings.get("proxy")
        if proxy_server:
            context_options["proxy"] = {"server": proxy_server}

        context = await self.browser.new_context(**context_options)
        self.contexts[key] = context
        return context

    async def _soft_wait_for_json(self, page) -> None:
        try:
            await page.wait_for_selector('script[type="application/json"]', timeout=8000)
        except Exception:
            pass
        try:
            await page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass

    async def _safe_body_text(self, page) -> str:
        try:
            return await page.locator("body").inner_text(timeout=3000)
        except Exception:
            return ""

    async def _record_from_meta(self, page, target: CrawlTarget) -> ProfileRecord | None:
        description = await page.evaluate(
            """() => {
                const meta = document.querySelector('meta[name="description"], meta[property="og:description"]');
                return meta ? meta.getAttribute("content") || "" : "";
            }"""
        )
        if not description:
            return None
        return ProfileRecord(
            username=target.username,
            profile_url=target.source_url or f"https://www.tiktok.com/@{target.username}",
            bio=description,
            source="public_meta",
            raw={"meta_description": description},
        )
