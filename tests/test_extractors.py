from tk_scrapy.extractors import extract_hashtags, parse_profile_payload


def test_parse_universal_payload():
    payload = {
        "__DEFAULT_SCOPE__": {
            "webapp.user-detail": {
                "userInfo": {
                    "user": {
                        "id": "1",
                        "uniqueId": "demo",
                        "nickname": "Demo",
                        "signature": "Beauty tips #makeup",
                        "verified": True,
                        "region": "US",
                    },
                    "stats": {
                        "followerCount": 12345,
                        "followingCount": 10,
                        "heartCount": 456,
                        "videoCount": 7,
                    },
                }
            }
        }
    }

    record = parse_profile_payload(payload, "demo")

    assert record is not None
    assert record.follower_count == 12345
    assert record.tags == ["makeup"]
    assert record.raw["direct_region"] == "US"


def test_parse_sigi_payload():
    payload = {
        "UserModule": {
            "users": {
                "demo": {
                    "id": "1",
                    "uniqueId": "demo",
                    "nickname": "Demo",
                    "signature": "Food #recipe",
                }
            },
            "stats": {
                "demo": {
                    "followerCount": "1000",
                    "followingCount": "5",
                    "heart": "200",
                    "videoCount": "3",
                }
            },
        }
    }

    record = parse_profile_payload(payload, "demo")

    assert record is not None
    assert record.follower_count == 1000
    assert record.likes_count == 200


def test_extract_hashtags_unicode():
    assert extract_hashtags("hello #美妆 #Makeup #makeup") == ["美妆", "makeup"]
