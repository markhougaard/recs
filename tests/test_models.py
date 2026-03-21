import pytest
from pydantic import ValidationError

from models import (
    CommitRequest,
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    DuplicateInfo,
    ExtractionResult,
    Place,
    Source,
)


def test_place_model_valid():
    """Place with all fields should serialize correctly."""
    p = Place(
        name="Early June",
        handle="earlyjuneparis",
        description="Wine bar near Canal St Martin",
        neighborhood="10th arrondissement",
    )
    assert p.name == "Early June"
    assert p.handle == "earlyjuneparis"
    assert p.description == "Wine bar near Canal St Martin"
    assert p.neighborhood == "10th arrondissement"


def test_place_model_minimal():
    """Place with only name should be valid — handle/description default to empty."""
    p = Place(name="Some Place")
    assert p.name == "Some Place"
    assert p.handle == ""
    assert p.description == ""
    assert p.neighborhood == ""
    assert p.type == "restaurant"


def test_place_model_with_type():
    """Place type should be preserved."""
    p = Place(name="Jungfraujoch", type="attraction")
    assert p.type == "attraction"


def test_extraction_result_roundtrip():
    """ExtractionResult should serialize to JSON and back without data loss."""
    original = ExtractionResult(
        source=Source(type="url", url="https://instagram.com/p/ABC/", account="test", title="Test"),
        location="Paris",
        tags=["paris", "restaurants"],
        places=[Place(name="Café Résumé", handle="cafe_resume", description="Great coffee")],
    )
    data = original.model_dump()
    restored = ExtractionResult(**data)
    assert restored == original


def test_source_type_validation():
    """Source type must be 'url' or 'screenshots' — anything else raises ValidationError."""
    with pytest.raises(ValidationError):
        Source(type="invalid", title="Test")


def test_commit_request_rejects_empty_places():
    """A commit request with zero places should fail validation."""
    with pytest.raises(ValidationError):
        CommitRequest(
            source=Source(type="url", title="Test"),
            places=[],
        )


def test_place_handle_strips_at_symbol():
    """If someone passes '@earlyjuneparis', the model should strip to 'earlyjuneparis'."""
    p = Place(name="Early June", handle="@earlyjuneparis")
    assert p.handle == "earlyjuneparis"


def test_place_handle_strips_multiple_at():
    """Multiple leading @ should all be stripped."""
    p = Place(name="Test", handle="@@handle")
    assert p.handle == "handle"


def test_source_url_type():
    s = Source(type="url", title="Test")
    assert s.type == "url"


def test_source_screenshots_type():
    s = Source(type="screenshots", title="Test")
    assert s.type == "screenshots"


def test_extraction_result_default_category():
    """ExtractionResult should default category to 'Restaurants'."""
    result = ExtractionResult(
        source=Source(type="url", title="Test"),
        places=[Place(name="A")],
    )
    assert result.category == "Restaurants"


def test_extraction_result_custom_category():
    """ExtractionResult should accept a custom category."""
    result = ExtractionResult(
        source=Source(type="url", title="Test"),
        places=[Place(name="A")],
        category="Hotels",
    )
    assert result.category == "Hotels"


def test_commit_request_default_category():
    """CommitRequest should default category to 'Restaurants'."""
    req = CommitRequest(
        source=Source(type="url", title="Test"),
        places=[Place(name="A")],
    )
    assert req.category == "Restaurants"


def test_commit_request_custom_category():
    """CommitRequest should accept a custom category."""
    req = CommitRequest(
        source=Source(type="url", title="Test"),
        places=[Place(name="A")],
        category="Cafes",
    )
    assert req.category == "Cafes"


def test_duplicate_info_model():
    """DuplicateInfo should hold name, status, and optional existing_file."""
    d = DuplicateInfo(name="Royal Garden", status="in_vault", existing_file="Royal Garden.md")
    assert d.name == "Royal Garden"
    assert d.status == "in_vault"
    assert d.existing_file == "Royal Garden.md"


def test_duplicate_info_new():
    """DuplicateInfo with status 'new' should have no existing_file."""
    d = DuplicateInfo(name="Test", status="new")
    assert d.existing_file is None


def test_duplicate_check_request():
    """DuplicateCheckRequest should accept place_names and overview_title."""
    req = DuplicateCheckRequest(place_names=["A", "B"], overview_title="Test Recs")
    assert req.place_names == ["A", "B"]
    assert req.overview_title == "Test Recs"


def test_duplicate_check_response():
    """DuplicateCheckResponse should hold places and overview info."""
    resp = DuplicateCheckResponse(
        places=[DuplicateInfo(name="A", status="new")],
        overview=DuplicateInfo(name="Test", status="new"),
    )
    assert len(resp.places) == 1
    assert resp.overview.status == "new"
