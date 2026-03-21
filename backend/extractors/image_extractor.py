import base64
import io
import json
import re

from anthropic import AsyncAnthropic
from PIL import Image

from config import settings
from models import ExtractionResult, Place, Source

MAX_IMAGE_BYTES = 4_800_000  # stay under Claude's 5MB limit


def compress_image(img_bytes: bytes, media_type: str) -> tuple[bytes, str]:
    """Compress an image to fit under Claude's 5MB limit. Returns (bytes, media_type)."""
    if len(img_bytes) <= MAX_IMAGE_BYTES:
        return img_bytes, media_type

    img = Image.open(io.BytesIO(img_bytes))
    img = img.convert("RGB")

    # Downscale if very large
    max_dim = 2048
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.LANCZOS)

    # Try decreasing JPEG quality until it fits
    for quality in (85, 70, 55, 40):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        if buf.tell() <= MAX_IMAGE_BYTES:
            return buf.getvalue(), "image/jpeg"

    # Last resort: aggressive resize
    img.thumbnail((1024, 1024), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=50)
    return buf.getvalue(), "image/jpeg"


def build_claude_messages(
    images: list[tuple[bytes, str]], account: str = ""
) -> list[dict]:
    """Build Claude API messages with image content blocks.

    images: list of (image_bytes, media_type) tuples.
    """
    content = []
    for img_bytes, media_type in images:
        img_bytes, media_type = compress_image(img_bytes, media_type)
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": base64.b64encode(img_bytes).decode(),
            },
        })

    prompt_text = (
        "These are screenshots from an Instagram post recommending places.\n"
        "Extract every place mentioned. For each, provide:\n"
        '- "name": the place name as shown in the image\n'
        '- "handle": the Instagram handle if visible (without @), or leave empty\n'
        '- "description": the description or quote shown in the image\n'
        '- "neighborhood": any location/area info visible\n'
        '- "type": the type of place — one of: restaurant, cafe, bakery, hotel, '
        "attraction, museum, park, city, town, lake, beach, hiking, shop, bar, wine bar\n\n"
        "Return ONLY a JSON object with:\n"
        '- "account": the Instagram account that posted (if visible)\n'
        '- "title": a suggested title for this collection\n'
        '- "location": the city or region these places are in\n'
        '- "places": array of places as described above\n\n'
        "Return raw JSON only, no markdown fencing."
    )
    if account:
        prompt_text += f"\n\nThe posting account is: {account}"

    content.append({"type": "text", "text": prompt_text})

    return [{"role": "user", "content": content}]


def parse_claude_response(text: str) -> dict:
    """Parse Claude's JSON response."""
    text = text.strip()

    # Strip markdown fences if present
    if text.startswith("```"):
        text = re.sub(r"^```\w*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
        text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object in text
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not parse Claude response as JSON: {text[:200]}")


async def extract_from_images(
    images: list[tuple[bytes, str]], account: str = ""
) -> ExtractionResult:
    """Extract places from screenshot images using Claude vision."""
    client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    messages = build_claude_messages(images, account)

    response = await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        messages=messages,
    )

    raw_text = response.content[0].text
    parsed = parse_claude_response(raw_text)

    places = []
    for p in parsed.get("places", []):
        places.append(Place(
            name=p.get("name", ""),
            handle=p.get("handle", ""),
            description=p.get("description", ""),
            neighborhood=p.get("neighborhood", ""),
            type=p.get("type", "restaurant"),
        ))

    source_account = account or parsed.get("account", "")
    location = parsed.get("location", "")
    tags = [location.lower()] if location else []

    return ExtractionResult(
        source=Source(
            type="screenshots",
            account=source_account,
            title=parsed.get("title", f"{source_account} recommendations"),
        ),
        location=location,
        tags=tags,
        places=places,
    )
