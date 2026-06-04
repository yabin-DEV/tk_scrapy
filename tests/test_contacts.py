from tk_scrapy.contacts import extract_contact_info


def test_extract_public_contacts():
    info = extract_contact_info(
        "Business: hello@example.co.uk",
        "https://maker.example.co.uk",
        "instagram.com/makerstudio youtube.com/@makerchannel",
    )

    assert info["emails"] == ["hello@example.co.uk"]
    assert "https://maker.example.co.uk" in info["websites"]
    assert info["instagram"] == "makerstudio"
    assert info["youtube"] == "makerchannel"
