from datetime import date

from models import ExtractionResult, Place

# Maps place type (from AI extraction) → Obsidian vault category
TYPE_TO_CATEGORY = {
    "restaurant": "Restaurants",
    "cafe": "Cafes",
    "bakery": "Bakeries",
    "hotel": "Hotels",
    "attraction": "Attractions",
    "museum": "Attractions",
    "park": "Attractions",
    "city": "Cities",
    "town": "Cities",
    "lake": "Lakes",
    "beach": "Attractions",
    "hiking": "Hiking",
    "shop": "Shops",
    "bar": "Restaurants",
    "wine bar": "Restaurants",
}


def category_for_place(place: Place) -> str:
    """Determine the vault category from place type."""
    return TYPE_TO_CATEGORY.get(place.type.lower(), "Restaurants")


def generate_overview_markdown(data: ExtractionResult, category: str = "Restaurants") -> str:
    """Generate an overview markdown page with wikilinks to all places."""
    today = date.today().isoformat()
    title = data.source.title
    account = data.source.account

    lines = [
        "---",
        f'title: "{title}"',
        "categories:",
        f"  - {category}",
        "tags:",
    ]
    for tag in data.tags:
        lines.append(f"  - {tag}")
    lines.extend([
        f'created: "{today}"',
        f'modified: "{today}"',
    ])
    if account:
        lines.extend([
            "url:",
            f"  - https://www.instagram.com/{account}/",
        ])
    lines.append("---")
    lines.append("")
    lines.append(f"# {title}")
    lines.append("")

    for i, place in enumerate(data.places, 1):
        if place.description:
            lines.append(f"{i}. [[{place.name}]] — {place.description}")
        else:
            lines.append(f"{i}. [[{place.name}]]")
    lines.append("")

    return "\n".join(lines)


def generate_place_markdown(place: Place, tags: list[str], category: str = "Restaurants") -> str:
    """Generate an individual place markdown page."""
    today = date.today().isoformat()
    category = category_for_place(place)

    lines = [
        "---",
        f'title: "{place.name}"',
    ]
    if place.handle:
        lines.extend([
            "url:",
            f"  - https://www.instagram.com/{place.handle}/",
        ])
    lines.extend([
        "categories:",
        f"  - {category}",
        "tags:",
    ])
    for tag in tags:
        lines.append(f"  - {tag}")
    lines.extend([
        f'created: "{today}"',
        f'modified: "{today}"',
        "---",
        "",
    ])

    return "\n".join(lines)
