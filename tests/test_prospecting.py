from tk_scrapy.prospecting import build_hashtag_list, parse_market_quotas


def test_parse_market_quotas():
    assert parse_market_quotas("US=200,GB:100") == {"US": 200, "GB": 100}


def test_build_hashtag_list_contains_market_and_keyword():
    pairs = build_hashtag_list(["DE"], ["papercraft"])

    assert any("papercraft" in tag for _, tag in pairs)
    assert all(market == "DE" for market, _ in pairs)
    assert all(" " not in tag for _, tag in pairs)
