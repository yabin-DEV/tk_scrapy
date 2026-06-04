from tk_scrapy.classifier import classify_creator
from tk_scrapy.region import infer_region


def test_classify_creator_with_multilingual_keywords():
    category, confidence, sources = classify_creator("每天分享美食和食谱 #food", ["food"])

    assert category == "food"
    assert confidence > 0.35
    assert sources


def test_region_direct_field_wins():
    code, name, confidence, source = infer_region(direct_region="JP", input_hint="US", bio="Tokyo")

    assert code == "JP"
    assert name == "Japan"
    assert confidence == 0.95
    assert source == "direct_profile_field"


def test_region_hint_used_when_no_direct_field():
    code, _, confidence, source = infer_region(input_hint="BR", bio="")

    assert code == "BR"
    assert confidence == 0.7
    assert source == "input_region_hint"
