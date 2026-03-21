from datetime import date
from unittest.mock import patch

import yaml

from tests.conftest import load_fixture, load_fixture_as_extraction_result
from markdown_gen import category_for_place, generate_overview_markdown, generate_place_markdown
from models import ExtractionResult, Place, Source


def _make_extraction(**overrides):
    defaults = {
        "source": Source(type="url", account="foodblogger", title="foodblogger recommendations"),
        "location": "Copenhagen",
        "tags": ["copenhagen", "restaurants"],
        "places": [
            Place(name="Royal Garden", handle="restaurant.royalgarden", description="Sizzling duck"),
            Place(name="Abrikos", handle="abrikos.cph", description="BLT sandwich"),
        ],
    }
    defaults.update(overrides)
    return ExtractionResult(**defaults)


@patch("markdown_gen.date")
def test_overview_markdown_has_frontmatter(mock_date):
    """Overview page should start with --- delimited YAML frontmatter."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = _make_extraction()
    md = generate_overview_markdown(data)
    assert md.startswith("---\n")
    parts = md.split("---")
    assert len(parts) >= 3
    # The YAML between the first two --- delimiters should parse
    frontmatter = yaml.safe_load(parts[1])
    assert frontmatter["title"] == "foodblogger recommendations"


@patch("markdown_gen.date")
def test_overview_markdown_has_wikilinks(mock_date):
    """Every place should appear as [[Place Name]] in the body."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = _make_extraction()
    md = generate_overview_markdown(data)
    assert "[[Royal Garden]]" in md
    assert "[[Abrikos]]" in md


@patch("markdown_gen.date")
def test_overview_markdown_escapes_yaml_special_chars(mock_date):
    """Titles with colons should not break YAML parsing."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = _make_extraction(
        source=Source(type="url", account="test", title="Paris: Best Restaurants #1"),
    )
    md = generate_overview_markdown(data)
    parts = md.split("---")
    frontmatter = yaml.safe_load(parts[1])
    assert "Paris" in frontmatter["title"]


@patch("markdown_gen.date")
def test_overview_markdown_includes_descriptions(mock_date):
    """Each wikilink should be followed by — and the place description."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = _make_extraction()
    md = generate_overview_markdown(data)
    assert "[[Royal Garden]] — Sizzling duck" in md
    assert "[[Abrikos]] — BLT sandwich" in md


@patch("markdown_gen.date")
def test_place_markdown_has_instagram_url(mock_date):
    """Place page should have url field with Instagram URL."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Early June", handle="earlyjuneparis")
    md = generate_place_markdown(place, ["paris", "restaurants"])
    assert "  - https://www.instagram.com/earlyjuneparis/" in md


@patch("markdown_gen.date")
def test_place_markdown_no_handle_omits_url(mock_date):
    """Place without handle should not have a url field."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Mystery Place")
    md = generate_place_markdown(place, ["restaurants"])
    assert "url:" not in md


@patch("markdown_gen.date")
def test_place_markdown_matches_vault_format(mock_date):
    """Generated place markdown must match the vault format."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Royal Garden", handle="restaurant.royalgarden")
    md = generate_place_markdown(place, ["copenhagen", "restaurants"])
    expected = load_fixture("sample_vault_place.md")
    assert md == expected


@patch("markdown_gen.date")
def test_overview_markdown_matches_vault_format(mock_date):
    """Generated overview markdown must match the vault format."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = ExtractionResult(
        source=Source(type="url", account="foodblogger", title="foodblogger recommendations"),
        location="Copenhagen",
        tags=["copenhagen", "restaurants"],
        places=[
            Place(name="Royal Garden", handle="restaurant.royalgarden", description="Sizzling duck"),
            Place(name="Abrikos", handle="abrikos.cph", description="BLT sandwich"),
            Place(name="Come Rice Kitchen", handle="come.rice.kitchen", description="Onigiri"),
        ],
    )
    md = generate_overview_markdown(data)
    expected = load_fixture("sample_vault_overview.md")
    assert md == expected


@patch("markdown_gen.date")
def test_markdown_gen_uses_correct_date_format(mock_date):
    """Dates should be in YYYY-MM-DD format."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Test")
    md = generate_place_markdown(place, ["restaurants"])
    assert '"2026-03-14"' in md


def test_category_for_place_maps_types():
    """Place types should map to the correct vault categories."""
    assert category_for_place(Place(name="X", type="restaurant")) == "Restaurants"
    assert category_for_place(Place(name="X", type="cafe")) == "Cafes"
    assert category_for_place(Place(name="X", type="bakery")) == "Bakeries"
    assert category_for_place(Place(name="X", type="hotel")) == "Hotels"
    assert category_for_place(Place(name="X", type="attraction")) == "Attractions"
    assert category_for_place(Place(name="X", type="museum")) == "Attractions"
    assert category_for_place(Place(name="X", type="city")) == "Cities"
    assert category_for_place(Place(name="X", type="lake")) == "Lakes"
    assert category_for_place(Place(name="X", type="hiking")) == "Hiking"
    assert category_for_place(Place(name="X", type="shop")) == "Shops"
    assert category_for_place(Place(name="X", type="unknown")) == "Restaurants"


@patch("markdown_gen.date")
def test_place_markdown_uses_inferred_category(mock_date):
    """Place markdown should use the category from place type, not hardcode."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Jungfraujoch", type="attraction")
    md = generate_place_markdown(place, ["switzerland"])
    assert "  - Attractions" in md
    assert "Personal" not in md


@patch("markdown_gen.date")
def test_overview_markdown_uses_travel_category(mock_date):
    """Overview pages should use Travel category, not Personal."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = _make_extraction()
    md = generate_overview_markdown(data)
    assert "  - Travel" in md
    assert "Personal" not in md


@patch("markdown_gen.date")
def test_markdown_gen_handles_accented_characters(mock_date):
    """Names like 'Café Résumé' should appear correctly."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Café Résumé", handle="cafe_resume")
    md = generate_place_markdown(place, ["paris"])
    assert 'title: "Café Résumé"' in md


@patch("markdown_gen.date")
def test_place_markdown_default_category(mock_date):
    """Default category should be Restaurants."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Test")
    md = generate_place_markdown(place, ["restaurants"])
    assert "  - Restaurants" in md


@patch("markdown_gen.date")
def test_place_markdown_custom_category(mock_date):
    """Passing a custom category should override the default."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    place = Place(name="Test Hotel")
    md = generate_place_markdown(place, ["hotels"], category="Hotels")
    assert "  - Hotels" in md
    assert "Personal" not in md


@patch("markdown_gen.date")
def test_overview_markdown_custom_category(mock_date):
    """Overview should use the passed category."""
    mock_date.today.return_value = date(2026, 3, 14)
    mock_date.side_effect = lambda *args, **kwargs: date(*args, **kwargs)
    data = _make_extraction()
    md = generate_overview_markdown(data, category="Cafes")
    assert "  - Cafes" in md
