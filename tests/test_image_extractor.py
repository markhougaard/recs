import pytest

from extractors.image_extractor import build_claude_messages, parse_claude_response


def test_build_claude_messages_single_image():
    """Single image should produce message with 1 image block + 1 text block."""
    images = [(b"fake-png-data", "image/png")]
    messages = build_claude_messages(images)
    assert len(messages) == 1
    content = messages[0]["content"]
    image_blocks = [b for b in content if b["type"] == "image"]
    text_blocks = [b for b in content if b["type"] == "text"]
    assert len(image_blocks) == 1
    assert len(text_blocks) == 1


def test_build_claude_messages_multiple_images():
    """Multiple images should all appear as separate image blocks."""
    images = [(b"img1", "image/png"), (b"img2", "image/jpeg"), (b"img3", "image/png")]
    messages = build_claude_messages(images)
    content = messages[0]["content"]
    image_blocks = [b for b in content if b["type"] == "image"]
    assert len(image_blocks) == 3


def test_build_claude_messages_with_account():
    """If account is provided, it should appear in the text prompt."""
    images = [(b"img", "image/png")]
    messages = build_claude_messages(images, account="service95")
    text = messages[0]["content"][-1]["text"]
    assert "service95" in text


def test_build_claude_messages_without_account():
    """Without account, the prompt should not mention a posting account."""
    images = [(b"img", "image/png")]
    messages = build_claude_messages(images)
    text = messages[0]["content"][-1]["text"]
    assert "The posting account is" not in text


def test_parse_claude_response_clean_json():
    text = '{"account": "test", "title": "Recs", "location": "Paris", "places": [{"name": "A"}]}'
    result = parse_claude_response(text)
    assert result["account"] == "test"
    assert len(result["places"]) == 1


def test_parse_claude_response_markdown_fenced():
    text = '```json\n{"account": "test", "title": "Recs", "location": "Paris", "places": []}\n```'
    result = parse_claude_response(text)
    assert result["account"] == "test"


def test_parse_claude_response_missing_optional_fields():
    text = '{"places": [{"name": "A"}]}'
    result = parse_claude_response(text)
    assert len(result["places"]) == 1


def test_parse_claude_response_garbage():
    with pytest.raises(ValueError, match="Could not parse"):
        parse_claude_response("This is not JSON at all")
