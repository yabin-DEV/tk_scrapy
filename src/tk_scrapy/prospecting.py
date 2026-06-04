from __future__ import annotations

import asyncio
import csv
import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx

from .config import crawler_settings
from .contacts import apply_contact_info, extract_contact_info, strip_html_text
from .models import CrawlTarget, ProfileRecord
from .public_client import TikTokPublicProfileClient
from .region import COUNTRY_NAMES
from .runner import _enrich_record
from .storage import CheckpointStore, write_records


TIKTOK_PROFILE_RE = re.compile(r"(?:https?://|//)(?:www\.)?tiktok\.com/@[A-Za-z0-9._-]+", re.IGNORECASE)

DEFAULT_MARKETS: dict[str, int] = {
    "US": 200,
    "GB": 200,
    "DE": 200,
    "FR": 200,
    "ES": 200,
    "IT": 200,
}

MARKET_LOCALE: dict[str, str] = {
    "US": "en-US",
    "GB": "en-GB",
    "DE": "de-DE",
    "FR": "fr-FR",
    "ES": "es-ES",
    "IT": "it-IT",
}

MARKET_TZ: dict[str, str] = {
    "US": "America/New_York",
    "GB": "Europe/London",
    "DE": "Europe/Berlin",
    "FR": "Europe/Paris",
    "ES": "Europe/Madrid",
    "IT": "Europe/Rome",
}

MARKET_HASHTAGS: dict[str, list[str]] = {
    "US": [
        # Core Home/Decor US
        "homedecor", "homeorganization", "kitchenorganization", "diyhome",
        "handmade", "crafts", "homemaking", "interiordesign", "diy",
        "sewing", "cleaningtips", "homehacks", "kitchenhacks",
        "candlemaking", "resinart", "cricut", "woodworking",
        # US Home extended
        "us_homedecor", "americanhome", "americanhomedecor",
        "ushomedecor", "ushome", "homeusa", "home_decor_usa",
        "interior_decoration", "homedesign", "homestyling",
        "dreamhome", "myhomevibes", "home_vibes",
        # US DIY extended
        "diy_usa", "diyhomedecor", "home_diys",
        "homeimprovement", "homeremodel", "diy_ideas",
        "diycrafts", "diyhacks", "diy_projects",
        "diy_tips", "diy_tutorial", "diy_hacks",
        "homeimprovementtips", "housetips", "housetweaks",
        # US Handmade/Crafts
        "us_handmade", "american_crafts", "crafts_usa",
        "handmade_usa", "etsyusa", "etsyfinds",
        "etsyfinds_usa", "smallbusinessusa", "smallbusinessusa",
        "supportsmallbusiness", "us_maker", "maker_usa",
        "makers_of_tiktok", "crafttok", "diy_crafts",
        # US Candles
        "candlebusiness", "candlebrand", "candlelove",
        "candleco", "candlecompany", "candle_shop",
        "candle_shop_usa", "candles_usa", "us_candles",
        "luxurycandles", "candle_unboxing", "candle_aesthetic",
        # US Resin
        "resinart_usa", "us_resin", "resin_us",
        "epoxy_resin", "resin_table", "resin_art",
        # US Kitchen
        "us_kitchen", "kitchen_decor", "kitchen_hacks",
        "kitchen_design", "kitchen_inspo", "pantryorganization",
        "kitchen_organization", "kitchengoals",
        # US Cleaning
        "cleaningtok", "cleaning_hacks", "cleaningtips",
        "cleaningus", "cleaning_usa", "cleaningtips",
        "cleaninghacks", "housecleaning", "clean_with_me",
        "cleaningroutine", "cleaning_tips",
        # US Garden
        "us_garden", "gardening_usa", "garden_usa",
        "backyard", "backyard_ideas", "backyard_oasis",
        "landscaping", "garden_design", "gardenhacks",
        "planttok", "plantmom", "plantdad", "plantlover",
        "indoor_plants", "balcony_garden", "urbangarden",
        # US Bedroom/Bathroom
        "bedroom_decor", "bedroommakeover", "bathroom_decor",
        "bathroom_remodel", "bedroominspo", "room_decor",
        # US Furniture
        "us_furniture", "furniture_usa", "furniture_making",
        "furniture_diy", "furniture_flip", "furniture_restoration",
        # US Broad lifestyle
        "us_lifestyle", "american_lifestyle", "life_in_usa",
        "us_life", "us_living", "usfinds",
        "amazon_finds", "amazonhomefinds", "amazonfinds",
        "amazonhome", "amazonmusthaves", "amazon_finds_usa",
        "targetfinds", "targethome", "walmartfinds",
        "us_renter", "renterfriendly", "renter_hacks",
        # Broader global
        "homedecor", "homeorganization", "kitchenorganization", "diy",
        "handmade", "crafts", "sewing", "candlemaking",
        "interiordesign", "homemaking", "cleaningtok",
        "woodworking", "knitting", "crochet",
    ],
    "GB": [
        # Core Home/Decor UK
        "homedecoruk", "homeorganization", "kitchenorg", "diyuk",
        "handmadeuk", "craftsuk", "ukhome", "interiordesignuk",
        "diyprojects", "sewinguk", "cleaningtok", "homehacks",
        "ukhomedecor", "britishhome", "uk_interiors",
        # UK DIY extended
        "diy_uk", "diy_ideas", "ukdiy", "ukdiy_ideas",
        "uk_hack", "ukhomehacks", "ukhomehack",
        "uk_crafts", "uk_craft", "crafts_uk", "craftuk",
        "craftsuk", "british_crafts", "handmade_uk", "handmadeuk",
        "uk_handmade", "uk_maker", "maker_uk",
        # UK Sewing
        "sewing_uk", "uk_sewing", "sewing_community_uk",
        # UK Candles
        "candle_uk", "uk_candles", "candleuk", "candlesuk",
        "uk_candle_co", "ukcandlecompany",
        # UK Resin
        "resin_uk", "resinart_uk", "resinartuk",
        # UK Kitchen/Food
        "uk_kitchen", "kitchen_uk", "ukfoodie",
        # UK Cleaning/Organization
        "cleaning_uk", "uk_cleaning", "cleaninghacks",
        "cleaningtips", "cleaningtips_uk",
        # UK Garden
        "uk_garden", "gardeninguk", "ukgardening",
        "garden_uk", "gardening_uk", "uk_gardener",
        "british_garden", "allotment", "allotment_life",
        # UK Bedroom/Bathroom
        "bedroom_uk", "bathroom_uk", "ukinteriors",
        "uk_interiors", "interiors_uk", "ukhome",
        # UK Furniture
        "furniture_uk", "uk_furniture",
        # UK broad lifestyle
        "uk_lifestyle", "british_lifestyle", "lifeintheuk",
        "uk_life", "ukliving", "uklivingroom",
        "ukhomefinds", "homefinds", "ukhomefinds",
        "ukhomedecor", "ukhomenest", "thenest_uk",
        "ukrenters", "renting_uk", "ukrenter",
        # Broader global
        "homedecor", "homeorganization", "diy",
        "handmade", "crafts", "sewing", "candlemaking",
        "interiordesign", "homemaking", "cleaningtok",
        "woodworking", "knitting", "crochet",
    ],
    "DE": [
        # Core DIY/Home/Decor
        "homedekor", "einrichten", "kuche", "diyde",
        "handmade_de", "basteln", "heimwerken", "interieur",
        "nahen", "diy_ideen", "cleaningtok", "wohnen",
        "hauseeinrichtung", "deko", "selbergemacht", "upcycling",
        "wohndeko", "kuchenorganisation", "badezimmer", "schlafzimmer",
        "garten", "diyprojekte", "handarbeit", "nahenanleitung",
        "mobelbau", "wohnideen", "womo", "homeoffice",
        "ordnerheld", "putztipps", "einrichtungstipps",
        "zimmerpflanzen", "lampe", "teelichtenglas",
        # German home/decor extended
        "wohnen_de", "wohnzimmer", "dekoideen", "einrichtung",
        "inneneinrichtung", "wohnraum", "einrichtungsideen",
        "landhaus_de", "bauernhaus_de",
        "holzbearbeitung", "holzarbeit", "werkeln",
        "kreativ_de", "kreativprojekte", "selbermachen",
        "rest_aktion", "restverwertung", "altes_neu",
        "mobel_restaurierung", "mobel_upcycling",
        # Kitchen/Food
        "kuche_decor", "kuche_tipps", "kuchen_tips",
        "mealprep_de", "vorratshaltung", "kuchen_planung",
        # Cleaning/Organization
        "putztipps_de", "putzen_de", "hausarbeit",
        "aufraumen", "ordnen", "ordnung_im_haus",
        "organisiertes_zuhause", "minimalistisch_wohnen",
        "ein_zimmer_aufraumen", "schrankorganisation",
        # Candles/Scents
        "kerzen_giessen", "kerzen_de", "duftkerzen",
        "duftkerze_giessen", "kerzen_selber_machen",
        # Resin/Arts
        "harz_giessen", "harz_kunst", "harz_de",
        "epoxidharz", "harz_tisch", "harz_projekte",
        # Sewing/Fabric
        "stoff_resteverwertung", "nah_tipps",
        "nahmaschine_projekte", "stoffen_quadrat",
        "badezimmer_decor", "badezimmer_ideen",
        "kissenbezug", "teelichtglas",
        # German lifestyle broad
        "leben_in_de", "alltag_in_de", "routine_de",
        "produktiv_de", "gesundes_zuhause",
        "pflanzen_de", "balkon_de", "terrasse_de",
        "garten_de", "gartengestaltung",
        # MORE: German decor/DIY niche
        "deko_selber_machen", "doityourself_de",
        "ideen_wohnen", "traumwohnung", "luxus_wohnen",
        "modern_wohnen", "skandinavisch_wohnen",
        "scandi_home", "hygge_wohnung", "hygge_zuhause",
        "wohnaccessoires", "accessoires_de",
        # MORE: German craft/DIY niche
        "bastel_tipps", "bastel_anleitung", "basteln_de",
        "kreativ_werkstatt", "kreativ_de",
        "fils_de", "filz_de", "kreativ_de_de",
        # MORE: German kitchen/food niche
        "kuche_design", "kuche_inspiration",
        "kuche_hacks", "kuche_gestaltung",
        "kuche_liebe", "food_in_de",
        # MORE: German gardening niche
        "garten_inspiration", "garten_de",
        "balkon_gestaltung", "balkon_pflanzen",
        "terrasse_gestaltung", "gARTEN",
        # MORE: German cleaning tips
        "cleaningtok_de", "cleaning_tips_de",
        "sauber_de", "haushalt_de",
        # MORE: German organization
        "organisation_de", "ordentlich_de",
        "minimalismus_de", "weniger_ist_mehr",
        # MORE: German candle/DIY
        "kerzen_de", "kerzen_tiktok",
        "duftkerzen_de", "kerzen_giessen_de",
        # MORE: Broad global hashtags (these often work best)
        "homedecor", "homeorganization", "kitchenorg",
        "diy", "handmade", "crafts", "interiordesign",
        "homemaking", "sewing", "woodworking",
        "knitting", "crochet", "candlemaking",
        "resincrafts", "upcycle", "homehacks",
        "organizationtok", "cleaningtips",
        # MORE: German rental/renter niche
        "renterfriendly", "renter_home",
        "mietwohnung", "wohnungen_de",
        "wohnung_de", "wohnungseinrichtung",
        # MORE: German DIY furniture
        "mobel_de", "mobel_projekte",
        "tischler_de", "tischler",
        "palettenmoebel", "palettenmobel",
        "holzmobel", "regal_bauen",
        "schrank_bauen", "schrank_selber_bauen",
        "commode_selbst_bauen",
    ],
    "FR": [
        "decomaison", "organisationmaison", "cuisine", "diyfr",
        "faitmain", "faitmainfr", "artisanat", "deco", "interieur",
        "couture", "bricolage", "maison", "maisondéco",
        "amenagement", "rangement", "decorationinterieur",
        "candellemaison", "resine", "patchwork", "tricot",
        "creativeman", "diyfrancais", "creatif",
        "rangements", "rangedeco", "cleaningtok",
    ],
    "ES": [
        # Core Home/Decor
        "decoracionhogar", "organizacionhogar", "cocina", "diy_es",
        "hechomano", "artesanias", "decoracion", "interiores",
        "costura", "manualidades", "cleaningtok", "hogar",
        "decoracioninterior", "disenodeinteriores", "arreglarhogar",
        "homedecor_es", "decohogar",
        # DIY extended
        "hazlotumismo", "hazlotu", "diy_ideas", "bricolaje", "bricolaje_es",
        "diy_espana", "manualidades_faciles", "manualidadescriativas",
        "manualidadesfaciles", "reciclaje_creativo", "reciclajecreativo",
        # Sewing
        "costuracreativa", "confeccion", "moda_sostenible",
        # Candles
        "velas", "velas_artesanales", "velasartesanales", "vela",
        # Resin
        "resina", "resina_creativa", "resina_epoxy", "resina_epoxidica",
        "arte_resina",
        # Kitchen/Food
        "cocina_facil", "cocinacreativa", "decoracioncocina",
        # Cleaning/Organization
        "limpieza", "limpiezahogar", "limpiezacasera",
        "organizacion", "organizacionhogar", "orden",
        # Garden
        "jardin", "jardineria", "jardines", "jardininterior",
        "plantas", "plantasinterior", "plantas_decasa", "balcon",
        "terraza", "terrazajardin",
        # Bedroom/Bathroom
        "dormitorio", "banodecorado", "bano", "dormitorio_dec",
        # Furniture
        "muebles", "muebles_diy", "restauracion_muebles",
        # Broad lifestyle
        "casadream", "casainfo", "vida_sostenible", "hogardecasa",
        # Broader global
        "homedecor", "homeorganization", "diy",
        "handmade", "crafts", "sewing", "candlemaking",
        "interiordesign", "homemaking", "cleaningtok",
        "woodworking", "knitting", "crochet",
    ],
    "IT": [
        # Core Home/Decor
        "arredamento", "decorazione", "decorazionecasa", "casedainspirare",
        "interni", "interniditalia", "designitalia", "homestyling_it",
        "casadream", "casafaiate", "homedecor_it",
        # DIY/Crafts
        "fai_date", "fateitamano", "artigianato", "artigianatoitaliano",
        "creativita", "creativita_it", "lavoretti", "manualita",
        "manualita_creative", "diy_italia", "riciclo_creativo",
        "upcycling_it", "riciclo creativo", "upcycling",
        # Sewing
        "cucito", "cucito creativo", "cucito creativo", "moda fai date",
        "sartoria", "cucitocreativo",
        # Candles/Scents
        "candele", "candele_artigianali", "candele_gg",
        # Resin/Arts
        "resina_epossidica", "resina_creativa", "arte_resina",
        "resin_art_it", "resin_art",
        # Kitchen/Food
        "cucinaitaliana", "cucina creativa", "ricette",
        # Cleaning/Organization
        "pulizie", "pulizie_casa", "organizzazione_casa",
        "orden_casa", "casa_ordinata", "organizzare_casa",
        "tips_casa", "tipscasa",
        # Garden
        "giardino", "giardinaggio", "giardinoitaliano",
        "balcone", "balcone_decorato", "terrazzo",
        "giardino_di_casa", "piante", "piante_da_interno",
        # Bedroom/Bathroom
        "camera_da_letto", "bagno", "bagno_design",
        "arredobagno", "cameraletto",
        # Home/Furniture broad
        "arredocasa", "arredamentoitalia", "arredointerni",
        "mobili", "mobili_design", "restyling_mobili",
        "restyling", "restyling_mobil",
        # Italian lifestyle broad
        "vita_italiana", "italia_home", "casa_italia",
        "italian_home", "italy_home", "la_mia_casa",
        "minimi_casa", "minimissimo",
        # Broader global hashtags
        "homedecor", "homeorganization", "diy",
        "handmade", "crafts", "sewing", "candlemaking",
        "interiordesign", "homemaking", "cleaningtok",
        "woodworking", "knitting", "crochet",
    ],
}

GLOBAL_HASHTAGS = [
    "homedecor", "homeorganization", "kitchenorganization", "diy",
    "handmade", "crafts", "sewing", "candlemaking", "interiordesign",
    "homemaking", "cleaningtok", "organizationtok", "diyprojects",
    "cricuthacks", "resincrafts", "woodworking", "knitting", "crochet",
]

ALLOWED_CATEGORIES = {"home", "crafts", "art", "lifestyle", "business"}


@dataclass(slots=True)
class DiscoveryCandidate:
    username: str
    profile_url: str
    market: str
    query: str
    search_source: str


def parse_market_quotas(value: str | None) -> dict[str, int]:
    if not value:
        return dict(DEFAULT_MARKETS)

    quotas: dict[str, int] = {}
    for item in re.split(r"[,;\s]+", value.strip()):
        if not item:
            continue
        if "=" in item:
            code, count = item.split("=", 1)
        elif ":" in item:
            code, count = item.split(":", 1)
        else:
            raise ValueError(f"Invalid market quota: {item}. Use US=200,GB=200.")
        quotas[code.strip().upper()] = int(count)
    return quotas


def build_hashtag_list(
    markets: list[str], extra_keywords: list[str] | None = None
) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    extra = [e.replace(" ", "") for e in (extra_keywords or [])]

    for market in markets:
        market_tags = MARKET_HASHTAGS.get(market, [])
        for tag in [*market_tags, *GLOBAL_HASHTAGS, *extra]:
            tag = tag.strip().lower().lstrip("#")
            if tag and tag not in seen:
                seen.add(tag)
                pairs.append((market, tag))
    return pairs


async def _scrape_hashtag_page(
    ctx,
    market: str,
    hashtag: str,
    scroll_rounds: int = 10,
    scroll_delay: float = 1.5,
) -> list[dict[str, Any]]:
    captured: list[dict[str, Any]] = []

    async def on_response(response):
        if "challenge/item_list" in response.url:
            try:
                body = await response.text()
                if len(body) > 100:
                    data = json.loads(body)
                    if data.get("itemList"):
                        captured.append(data)
            except Exception:
                pass

    page = await ctx.new_page()
    try:
        page.on("response", on_response)
        await page.goto(
            f"https://www.tiktok.com/tag/{quote_plus(hashtag)}",
            timeout=12000,
            wait_until="domcontentloaded",
        )
        await asyncio.sleep(2)

        for _ in range(scroll_rounds):
            try:
                await page.evaluate("window.scrollBy(0, 600)")
            except Exception:
                # Page may have crashed; stop scrolling this tab
                break
            await asyncio.sleep(scroll_delay)
    except Exception:
        pass
    finally:
        try:
            await page.close()
        except Exception:
            pass

    return captured


async def _discover_candidates(
    quotas: dict[str, int],
    extra_keywords: list[str] | None,
    max_search_pages: int,
    search_delay_seconds: float,
    stop_after_empty_searches: int = 25,
) -> list[DiscoveryCandidate]:
    from playwright.async_api import async_playwright

    real_ua = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.6422.142 Safari/537.36"
    )

    hashtag_pairs = build_hashtag_list(list(quotas), extra_keywords)
    random.shuffle(hashtag_pairs)  # Randomize order each run
    max_pages = min(max_search_pages, len(hashtag_pairs))
    hashtag_pairs = hashtag_pairs[:max_pages]

    all_creators: dict[str, DiscoveryCandidate] = {}
    empty_count = 0

    print(f"[discover] Will scrape {len(hashtag_pairs)} hashtag pages across {len(quotas)} markets")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        contexts: dict[str, Any] = {}
        try:
            for idx, (market, hashtag) in enumerate(hashtag_pairs, start=1):
                # Use single global context for discovery (en-US gives broader results)
                if "global" not in contexts:
                    contexts["global"] = await browser.new_context(
                        locale="en-US",
                        timezone_id="America/New_York",
                        user_agent=real_ua,
                        viewport={"width": 1366, "height": 768},
                    )
                ctx = contexts["global"]

                captured = await _scrape_hashtag_page(ctx, market, hashtag, scroll_rounds=6, scroll_delay=1.0)
                page_creators = 0

                for data in captured:
                    for item in data.get("itemList", []):
                        author = item.get("author", {})
                        uid = author.get("uniqueId", "")
                        if uid and uid not in all_creators:
                            all_creators[uid] = DiscoveryCandidate(
                                username=uid,
                                profile_url=f"https://www.tiktok.com/@{uid}",
                                market=market,
                                query=hashtag,
                                search_source="hashtag_item_list",
                            )
                            page_creators += 1

                if page_creators == 0:
                    empty_count += 1
                else:
                    empty_count = 0

                print(
                    f"[discover {idx}/{len(hashtag_pairs)}] #{hashtag} ({market}): "
                    f"{len(captured)} API responses, +{page_creators} new, "
                    f"total={len(all_creators)}"
                )

                if empty_count >= stop_after_empty_searches:
                    print("[discover] Too many empty hashtag pages, stopping early")
                    break

                await asyncio.sleep(search_delay_seconds + random.random())

        except Exception:
            raise
        finally:
            for c in contexts.values():
                try:
                    await c.close()
                except Exception:
                    pass

    print(f"[discover] Total unique creators found: {len(all_creators)}")
    return list(all_creators.values())


async def discover_leads(
    output_path: str,
    config: dict[str, Any],
    quotas: dict[str, int] | None = None,
    extra_keywords: list[str] | None = None,
    max_search_pages: int = 20,
    search_delay_seconds: float = 1.5,
    deep_contact: bool = False,
    stop_after_empty_searches: int = 25,
) -> list[ProfileRecord]:
    selected_quotas = quotas or dict(DEFAULT_MARKETS)
    records_by_market: dict[str, list[ProfileRecord]] = {
        market: [] for market in selected_quotas
    }
    seen_usernames: set[str] = set()
    output = Path(output_path)
    checkpoint = CheckpointStore(output.with_suffix(".discover.sqlite"))

    candidates = await _discover_candidates(
        selected_quotas,
        extra_keywords=extra_keywords,
        max_search_pages=max_search_pages,
        search_delay_seconds=search_delay_seconds,
        stop_after_empty_searches=stop_after_empty_searches,
    )

    if not candidates or all(q <= 0 for q in selected_quotas.values()):
        write_records([], output_path)
        checkpoint.close()
        return []

    settings = crawler_settings(config)
    concurrency = max(1, int(settings.get("concurrency", 2)))
    semaphore = asyncio.Semaphore(concurrency)

    try:
        async with TikTokPublicProfileClient(config) as public_client:

            async def enrich(candidate: DiscoveryCandidate) -> ProfileRecord | None:
                async with semaphore:
                    if _quota_full(records_by_market, selected_quotas, candidate.market):
                        return None
                    key = candidate.username.lower()
                    if key in seen_usernames:
                        return None
                    seen_usernames.add(key)

                    target = CrawlTarget(
                        username=candidate.username,
                        source_url=candidate.profile_url,
                        region_hint=candidate.market,
                        proxy_region=candidate.market.lower(),
                    )
                    cached = checkpoint.get_success(candidate.username)
                    if cached:
                        record = cached
                    else:
                        record = await public_client.fetch_profile(target)
                        _enrich_record(record, target, config)
                        checkpoint.upsert(record)

                    record.target_market = candidate.market
                    record.raw["discovery_query"] = candidate.query
                    record.raw["search_source"] = candidate.search_source
                    apply_contact_info(record)

                    if deep_contact and record.websites:
                        await _enrich_deep_contact(record)
                        checkpoint.upsert(record)

                    _score_lead(record)
                    if (
                        _passes_filter(record)
                        and not _quota_full(records_by_market, selected_quotas, candidate.market)
                    ):
                        market_records = records_by_market[candidate.market]
                        market_records.append(record)
                        print(
                            f"[{candidate.market} {len(market_records)}/{selected_quotas[candidate.market]}] "
                            f"{record.username}: score={record.lead_score:.2f} "
                            f"contact={bool(record.emails or record.websites)}"
                        )
                        _write_current_records(records_by_market, selected_quotas, output_path)
                        return record
                    return None

            candidate_iter = iter(candidates)
            in_flight: set[asyncio.Task] = set()

            def submit_next() -> None:
                while len(in_flight) < concurrency and not _all_quotas_full(
                    records_by_market, selected_quotas
                ):
                    try:
                        candidate = next(candidate_iter)
                    except StopIteration:
                        return
                    if _quota_full(records_by_market, selected_quotas, candidate.market):
                        continue
                    in_flight.add(asyncio.create_task(enrich(candidate)))

            submit_next()
            while in_flight and not _all_quotas_full(records_by_market, selected_quotas):
                done, in_flight = await asyncio.wait(
                    in_flight, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    task.result()
                submit_next()

        all_records = _write_current_records(records_by_market, selected_quotas, output_path)
        return all_records
    finally:
        checkpoint.close()


def _score_lead(record: ProfileRecord) -> None:
    category_score = (
        record.category_confidence if record.category in ALLOWED_CATEGORIES else 0.0
    )
    region_score = record.region_confidence
    contact_score = 0.12 if record.emails else 0.08 if record.websites else 0.0
    status_score = 0.1 if record.status == "ok" else 0.0
    record.lead_score = min(
        1.0, (category_score * 0.45) + (region_score * 0.35) + contact_score + status_score
    )
    parts: list[str] = []
    if record.category in ALLOWED_CATEGORIES:
        parts.append(f"category:{record.category}")
    if record.region_code:
        parts.append(f"region:{record.region_code}:{record.region_source}")
    if record.emails:
        parts.append("public_email")
    elif record.websites:
        parts.append("public_website")
    record.lead_reason = ";".join(parts)


def _passes_filter(record: ProfileRecord) -> bool:
    if record.status != "ok":
        return False
    if (
        record.target_market
        and record.region_code
        and record.region_code != record.target_market
    ):
        return False
    if record.region_confidence < 0.6:
        return False
    return record.category in ALLOWED_CATEGORIES and record.category_confidence >= 0.35


def _all_quotas_full(
    records_by_market: dict[str, list[ProfileRecord]], quotas: dict[str, int]
) -> bool:
    return all(
        len(records_by_market[market]) >= quota for market, quota in quotas.items()
    )


def _quota_full(
    records_by_market: dict[str, list[ProfileRecord]],
    quotas: dict[str, int],
    market: str,
) -> bool:
    return len(records_by_market.get(market, [])) >= quotas.get(market, 0)


def _write_current_records(
    records_by_market: dict[str, list[ProfileRecord]],
    quotas: dict[str, int],
    output_path: str,
) -> list[ProfileRecord]:
    all_records: list[ProfileRecord] = []
    for market in quotas:
        all_records.extend(records_by_market[market])
    all_records.sort(
        key=lambda item: (item.target_market, -item.lead_score, item.username.lower())
    )
    write_records(all_records, output_path)
    return all_records


async def _enrich_deep_contact(record: ProfileRecord) -> None:
    texts: list[str] = []
    websites = [url for url in record.websites if _is_safe_public_url(url)]
    if not websites:
        return
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for url in websites[:3]:
            try:
                response = await client.get(url)
            except httpx.HTTPError:
                continue
            if response.status_code >= 400 or "text/html" not in response.headers.get(
                "content-type", ""
            ):
                continue
            texts.append(strip_html_text(response.text[:200000]))
    if texts:
        info = extract_contact_info(record.bio, record.bio_url, *texts)
        record.emails = list(dict.fromkeys([*record.emails, *info["emails"]]))
        record.websites = list(dict.fromkeys([*record.websites, *info["websites"]]))
        if not record.instagram:
            record.instagram = info["instagram"]
        if not record.youtube:
            record.youtube = info["youtube"]
        sources = [record.contact_source, info["contact_source"], "deep_public_website"]
        record.contact_source = ",".join(
            part
            for part in dict.fromkeys(",".join(sources).split(","))
            if part
        )


def _is_safe_public_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    hostname = parsed.hostname or ""
    return not hostname.endswith("tiktok.com")


def write_candidate_seed_file(candidates: list[DiscoveryCandidate], output: str | Path) -> None:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["username", "profile_url", "market", "query", "search_source"]
        )
        writer.writeheader()
        for candidate in candidates:
            writer.writerow(
                {
                    "username": candidate.username,
                    "profile_url": candidate.profile_url,
                    "market": candidate.market,
                    "query": candidate.query,
                    "search_source": candidate.search_source,
                }
            )
