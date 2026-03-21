import asyncio
import json
import re

import httpx

from config import settings
from models import ExtractionResult, Place, Source


def extract_shortcode(url: str) -> str:
    """Extract Instagram shortcode from a post or reel URL."""
    pattern = r"instagram\.com/(?:p|reel)/([A-Za-z0-9_-]+)"
    match = re.search(pattern, url)
    if not match:
        raise ValueError(f"Not a valid Instagram post URL: {url}")
    return match.group(1)


def fetch_caption_sync(shortcode: str) -> tuple[str, str]:
    """Fetch caption and owner from an Instagram post (synchronous).

    Returns (caption, owner_username).
    """
    import instaloader

    L = instaloader.Instaloader()
    try:
        post = instaloader.Post.from_shortcode(L.context, shortcode)
        return (post.caption or "", post.owner_username or "")
    except Exception as e:
        raise RuntimeError(
            f"Failed to fetch Instagram post. Instagram may be rate-limiting "
            f"requests — try using screenshots instead. Error: {e}"
        )


def parse_ollama_response(text: str) -> list[dict]:
    """Parse JSON from Ollama response, handling fences and preamble."""
    text = text.strip()

    # Strip markdown fences
    if text.startswith("```"):
        text = re.sub(r"^```\w*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
        text = text.strip()

    # Try direct parse
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
        if isinstance(result, dict) and "places" in result:
            return result["places"]
        if isinstance(result, dict):
            return [result]
    except json.JSONDecodeError:
        pass

    # Try to find JSON array in text
    match = re.search(r"\[[\s\S]*\]", text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Try to find JSON object in text
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            result = json.loads(match.group())
            if isinstance(result, dict) and "places" in result:
                return result["places"]
            return [result]
        except json.JSONDecodeError:
            pass

    return []


async def extract_from_ollama(caption: str) -> list[dict]:
    """Send caption to Ollama for structured extraction."""
    prompt = (
        "You are extracting place recommendations from an Instagram post caption.\n"
        "Return ONLY a JSON array of objects with these fields:\n"
        '- "name": the real name of the place (not the Instagram handle)\n'
        '- "handle": the full Instagram handle exactly as written after @ (without the @ symbol)\n'
        '- "description": the food/drink item or brief description mentioned for this place\n'
        '- "neighborhood": the neighborhood or area if mentioned\n'
        '- "type": the type of place — one of: restaurant, cafe, bakery, hotel, '
        "attraction, museum, park, city, town, lake, beach, hiking, shop, bar, wine bar\n\n"
        "If no places are found, return an empty array [].\n\n"
        f"Caption: {caption}"
    )

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            f"{settings.OLLAMA_URL}/api/generate",
            json={
                "model": settings.OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return parse_ollama_response(data.get("response", ""))


async def extract_from_url(url: str) -> ExtractionResult:
    """Full URL extraction pipeline: fetch caption via Instaloader, extract via Ollama."""
    shortcode = extract_shortcode(url)
    caption, owner = await asyncio.to_thread(fetch_caption_sync, shortcode)

    if not caption:
        raise RuntimeError("Post has no caption")

    raw_places = await extract_from_ollama(caption)

    places = []
    for p in raw_places:
        places.append(Place(
            name=p.get("name", ""),
            handle=p.get("handle", ""),
            description=p.get("description", ""),
            neighborhood=p.get("neighborhood", ""),
            type=p.get("type", "restaurant"),
        ))

    return ExtractionResult(
        source=Source(
            type="url",
            url=url,
            account=owner,
            title=f"{owner} recommendations",
        ),
        location="",
        tags=[],
        places=places,
    )
