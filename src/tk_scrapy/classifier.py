from __future__ import annotations

import re
from collections import Counter


CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "beauty": [
        "beauty",
        "makeup",
        "skincare",
        "cosmetic",
        "maquillaje",
        "belleza",
        "beauté",
        "护肤",
        "美妆",
        "化妆",
        "美容",
        "メイク",
        "스킨케어",
        "مكياج",
    ],
    "fashion": [
        "fashion",
        "style",
        "outfit",
        "ootd",
        "moda",
        "mode",
        "穿搭",
        "时尚",
        "服装",
        "ファッション",
        "패션",
    ],
    "food": [
        "food",
        "recipe",
        "cook",
        "chef",
        "restaurant",
        "comida",
        "receta",
        "cuisine",
        "料理",
        "美食",
        "食谱",
        "グルメ",
        "요리",
        "طعام",
    ],
    "fitness": [
        "fitness",
        "gym",
        "workout",
        "health",
        "yoga",
        "fit",
        "健身",
        "瑜伽",
        "筋トレ",
        "운동",
    ],
    "travel": [
        "travel",
        "trip",
        "hotel",
        "wander",
        "viaje",
        "voyage",
        "旅游",
        "旅行",
        "旅遊",
        "여행",
        "السفر",
    ],
    "gaming": [
        "gaming",
        "game",
        "gamer",
        "esports",
        "streamer",
        "游戏",
        "遊戲",
        "実況",
        "게임",
        "لاعب",
    ],
    "tech": [
        "tech",
        "ai",
        "software",
        "coding",
        "developer",
        "gadgets",
        "科技",
        "数码",
        "编程",
        "テック",
        "개발",
    ],
    "education": [
        "education",
        "learn",
        "teacher",
        "study",
        "tips",
        "tutorial",
        "教育",
        "学习",
        "老師",
        "勉強",
        "공부",
    ],
    "finance": [
        "finance",
        "invest",
        "money",
        "trading",
        "crypto",
        "stocks",
        "财务",
        "投资",
        "理财",
        "投資",
        "仮想通貨",
    ],
    "music": [
        "music",
        "singer",
        "song",
        "dj",
        "rap",
        "band",
        "音乐",
        "音樂",
        "歌手",
        "음악",
        "موسيقى",
    ],
    "dance": [
        "dance",
        "dancer",
        "choreo",
        "ballet",
        "舞蹈",
        "跳舞",
        "ダンス",
        "댄스",
        "رقص",
    ],
    "comedy": [
        "comedy",
        "funny",
        "meme",
        "humor",
        "joke",
        "喜剧",
        "搞笑",
        "お笑い",
        "코미디",
        "كوميديا",
    ],
    "sports": [
        "sports",
        "football",
        "basketball",
        "soccer",
        "nba",
        "fifa",
        "运动",
        "體育",
        "スポーツ",
        "스포츠",
    ],
    "automotive": [
        "car",
        "auto",
        "cars",
        "motor",
        "racing",
        "汽车",
        "汽車",
        "車",
        "자동차",
    ],
    "home": [
        "home",
        "home decor",
        "homedecor",
        "decor",
        "interior",
        "decor",
        "diy",
        "garden",
        "organization",
        "organizing",
        "kitchen",
        "storage",
        "cleaning",
        "家居",
        "装修",
        "インテリア",
        "인테리어",
    ],
    "crafts": [
        "craft",
        "crafts",
        "handmade",
        "diy",
        "sewing",
        "crochet",
        "knitting",
        "cricut",
        "resin",
        "candle",
        "embroidery",
        "macrame",
        "woodworking",
        "pottery",
        "artesania",
        "artesanía",
        "manualidades",
        "basteln",
        "handarbeit",
        "bricolage",
        "loisirs créatifs",
        "couture",
        "fait main",
        "handwerk",
        "手工",
        "手作",
        "工艺",
        "ハンドメイド",
        "공예",
    ],
    "business": [
        "business",
        "entrepreneur",
        "startup",
        "marketing",
        "brand",
        "电商",
        "创业",
        "ビジネス",
        "사업",
    ],
    "news": [
        "news",
        "politics",
        "current",
        "reporter",
        "journalist",
        "新闻",
        "ニュース",
        "뉴스",
        "أخبار",
    ],
    "art": [
        "art",
        "artist",
        "drawing",
        "design",
        "photo",
        "摄影",
        "艺术",
        "設計",
        "アート",
        "예술",
    ],
    "lifestyle": [
        "lifestyle",
        "life",
        "daily",
        "vlog",
        "creator",
        "生活",
        "日常",
        "ライフ",
        "브이로그",
    ],
}


def classify_creator(
    bio: str,
    tags: list[str],
    display_name: str = "",
    type_hint: str | None = None,
    min_confidence: float = 0.35,
) -> tuple[str, float, list[str]]:
    if type_hint:
        normalized = _normalize_label(type_hint)
        return normalized, 0.92, ["input_type_hint"]

    text = " ".join([display_name, bio, " ".join(tags)]).lower()
    token_text = _normalize_text(text)
    scores: Counter[str] = Counter()
    sources: dict[str, list[str]] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            key = keyword.lower()
            if _keyword_matches(key, token_text, tags):
                weight = 2 if key in tags else 1
                scores[category] += weight
                sources.setdefault(category, []).append(key)

    if not scores:
        return "unknown", 0.0, []

    category, score = scores.most_common(1)[0]
    confidence = min(0.95, 0.25 + (score / 8))
    if confidence < min_confidence:
        return "unknown", confidence, sources.get(category, [])[:5]
    return category, confidence, sources.get(category, [])[:5]


def _normalize_label(value: str) -> str:
    text = value.strip().lower()
    text = re.sub(r"\s+", "_", text)
    return text or "unknown"


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.lower())


def _keyword_matches(keyword: str, text: str, tags: list[str]) -> bool:
    if keyword in tags:
        return True
    if re.search(r"[\u0080-\uffff]", keyword):
        return keyword in text
    return re.search(rf"\b{re.escape(keyword)}\b", text) is not None
