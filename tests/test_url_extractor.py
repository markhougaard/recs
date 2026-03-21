import pytest

from extractors.url_extractor import extract_shortcode, parse_ollama_response


def test_extract_shortcode_from_standard_url():
    assert extract_shortcode("https://www.instagram.com/p/DVJtcxBDBO5/") == "DVJtcxBDBO5"


def test_extract_shortcode_from_url_with_params():
    assert extract_shortcode("https://instagram.com/p/DVJtcxBDBO5/?img_index=3") == "DVJtcxBDBO5"


def test_extract_shortcode_from_reel():
    assert extract_shortcode("https://www.instagram.com/reel/ABC123/") == "ABC123"


def test_extract_shortcode_rejects_non_instagram():
    with pytest.raises(ValueError):
        extract_shortcode("https://twitter.com/user/status/123")


def test_extract_shortcode_rejects_profile_url():
    with pytest.raises(ValueError):
        extract_shortcode("https://instagram.com/someuser")


def test_parse_ollama_response_clean_json():
    text = '[{"name": "Place A", "handle": "placea", "description": "Good food"}]'
    result = parse_ollama_response(text)
    assert len(result["places"]) == 1
    assert result["places"][0]["name"] == "Place A"


def test_parse_ollama_response_markdown_fenced():
    text = '```json\n[{"name": "Place A", "handle": "placea"}]\n```'
    result = parse_ollama_response(text)
    assert len(result["places"]) == 1
    assert result["places"][0]["name"] == "Place A"


def test_parse_ollama_response_with_preamble():
    text = 'Here are the places:\n[{"name": "Place A", "handle": "placea"}]'
    result = parse_ollama_response(text)
    assert len(result["places"]) == 1


def test_parse_ollama_response_empty_array():
    result = parse_ollama_response("[]")
    assert result["places"] == []


def test_parse_ollama_response_garbage():
    result = parse_ollama_response("I don't know what you mean")
    assert result["places"] == []


def test_parse_ollama_response_partial_fields():
    text = '[{"name": "Place A"}]'
    result = parse_ollama_response(text)
    assert len(result["places"]) == 1
    assert result["places"][0]["name"] == "Place A"


def test_parse_ollama_response_object_with_places():
    text = '{"places": [{"name": "A"}, {"name": "B"}]}'
    result = parse_ollama_response(text)
    assert len(result["places"]) == 2


def test_parse_ollama_response_with_location():
    text = '{"location": "Copenhagen", "places": [{"name": "A"}]}'
    result = parse_ollama_response(text)
    assert result["location"] == "Copenhagen"
    assert len(result["places"]) == 1


def test_parse_ollama_response_array_has_empty_location():
    text = '[{"name": "A"}]'
    result = parse_ollama_response(text)
    assert result["location"] == ""


def test_instaloader_fetch_mocked(mocker):
    """Mock Instaloader and verify caption + owner extraction."""
    mock_post = mocker.MagicMock()
    mock_post.caption = "Great food at @restaurant"
    mock_post.owner_username = "foodie"

    mocker.patch(
        "instaloader.Post.from_shortcode",
        return_value=mock_post,
    )
    mocker.patch("instaloader.Instaloader")

    from extractors.url_extractor import fetch_caption_sync

    caption, owner = fetch_caption_sync("ABC123")
    assert caption == "Great food at @restaurant"
    assert owner == "foodie"


def test_instaloader_failure_returns_clear_error(mocker):
    """When Instaloader raises, the extractor should return a structured error."""
    mocker.patch(
        "instaloader.Post.from_shortcode",
        side_effect=Exception("401 Unauthorized"),
    )
    mocker.patch("instaloader.Instaloader")

    from extractors.url_extractor import fetch_caption_sync

    with pytest.raises(RuntimeError, match="screenshots instead"):
        fetch_caption_sync("ABC123")
