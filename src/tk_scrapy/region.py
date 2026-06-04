from __future__ import annotations

import re
from urllib.parse import urlparse


COUNTRY_NAMES: dict[str, str] = {
    "US": "United States",
    "GB": "United Kingdom",
    "CA": "Canada",
    "AU": "Australia",
    "JP": "Japan",
    "KR": "South Korea",
    "CN": "China",
    "TW": "Taiwan",
    "HK": "Hong Kong",
    "SG": "Singapore",
    "MY": "Malaysia",
    "ID": "Indonesia",
    "TH": "Thailand",
    "VN": "Vietnam",
    "PH": "Philippines",
    "IN": "India",
    "BR": "Brazil",
    "MX": "Mexico",
    "ES": "Spain",
    "FR": "France",
    "DE": "Germany",
    "IT": "Italy",
    "TR": "Turkey",
    "SA": "Saudi Arabia",
    "AE": "United Arab Emirates",
    "EG": "Egypt",
    "RU": "Russia",
    "UA": "Ukraine",
}

COUNTRY_TERMS: dict[str, list[str]] = {
    "US": ["united states", "usa", "u.s.", "new york", "los angeles", "california", "miami"],
    "GB": ["united kingdom", "uk", "london", "england", "manchester"],
    "JP": ["japan", "tokyo", "osaka", "日本", "東京", "大阪"],
    "KR": ["korea", "seoul", "한국", "서울"],
    "CN": ["china", "mainland china", "中国", "北京", "上海", "广州", "深圳"],
    "TW": ["taiwan", "台灣", "台湾", "taipei", "台北"],
    "HK": ["hong kong", "香港"],
    "SG": ["singapore", "新加坡"],
    "MY": ["malaysia", "kuala lumpur", "马来西亚", "吉隆坡"],
    "ID": ["indonesia", "jakarta", "bali"],
    "TH": ["thailand", "bangkok", "ประเทศไทย", "กรุงเทพ"],
    "VN": ["vietnam", "hanoi", "saigon", "ho chi minh", "việt nam"],
    "PH": ["philippines", "manila", "pinoy"],
    "IN": ["india", "mumbai", "delhi", "भारत"],
    "BR": ["brazil", "brasil", "são paulo", "rio de janeiro"],
    "MX": ["mexico", "méxico", "cdmx"],
    "ES": ["spain", "españa", "madrid", "barcelona"],
    "FR": ["france", "paris"],
    "DE": ["germany", "deutschland", "berlin"],
    "IT": ["italy", "italia", "rome", "milano"],
    "TR": ["turkey", "türkiye", "istanbul"],
    "SA": ["saudi", "riyadh", "السعودية", "الرياض"],
    "AE": ["dubai", "uae", "emirates", "دبي"],
    "EG": ["egypt", "cairo", "مصر", "القاهرة"],
    "RU": ["russia", "moscow", "россия", "москва"],
    "UA": ["ukraine", "kyiv", "україна", "київ"],
}


def infer_region(
    direct_region: str | None = None,
    input_hint: str | None = None,
    bio: str = "",
    display_name: str = "",
    bio_url: str = "",
) -> tuple[str, str, float, str]:
    direct = normalize_region_code(direct_region)
    if direct:
        return direct, COUNTRY_NAMES.get(direct, direct), 0.95, "direct_profile_field"

    text = f"{display_name} {bio}".lower()
    for code, terms in COUNTRY_TERMS.items():
        for term in terms:
            if _term_matches(term, text):
                return code, COUNTRY_NAMES.get(code, code), 0.62, f"text_keyword:{term}"

    tld_code = _country_from_url_tld(bio_url)
    if tld_code:
        return tld_code, COUNTRY_NAMES.get(tld_code, tld_code), 0.45, "bio_url_tld"

    hint = normalize_region_code(input_hint)
    if hint:
        return hint, COUNTRY_NAMES.get(hint, hint), 0.7, "input_region_hint"

    script_code, source = _region_from_script(text)
    if script_code:
        return script_code, COUNTRY_NAMES.get(script_code, script_code), 0.38, source

    return "", "", 0.0, ""


def normalize_region_code(value: str | None) -> str:
    if not value:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    text = text.upper().replace("-", "_")

    aliases = {
        "USA": "US",
        "UNITED_STATES": "US",
        "UK": "GB",
        "UNITED_KINGDOM": "GB",
        "JAPAN": "JP",
        "KOREA": "KR",
        "SOUTH_KOREA": "KR",
        "BRAZIL": "BR",
        "BRASIL": "BR",
        "INDONESIA": "ID",
    }
    if text in aliases:
        return aliases[text]
    if len(text) == 2 and text.isalpha():
        return text
    return ""


def _term_matches(term: str, text: str) -> bool:
    if re.search(r"[\u0080-\uffff]", term):
        return term.lower() in text
    return re.search(rf"\b{re.escape(term.lower())}\b", text) is not None


def _country_from_url_tld(url: str) -> str:
    if not url:
        return ""
    try:
        hostname = urlparse(url if "://" in url else f"https://{url}").hostname or ""
    except ValueError:
        return ""
    tld = hostname.rsplit(".", 1)[-1].upper()
    return tld if tld in COUNTRY_NAMES else ""


def _region_from_script(text: str) -> tuple[str, str]:
    if re.search(r"[\u3040-\u30ff]", text):
        return "JP", "script:jp_kana"
    if re.search(r"[\uac00-\ud7af]", text):
        return "KR", "script:korean"
    if re.search(r"[\u0e00-\u0e7f]", text):
        return "TH", "script:thai"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "CN", "script:cjk_ambiguous"
    if re.search(r"[\u0600-\u06ff]", text):
        return "SA", "script:arabic_ambiguous"
    if re.search(r"[\u0400-\u04ff]", text):
        return "RU", "script:cyrillic_ambiguous"
    return "", ""
