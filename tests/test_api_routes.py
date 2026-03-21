import io

import pytest


def test_health_endpoint(client):
    """GET /api/health returns 200 with dependency status."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert "ollama" in data
    assert "github" in data
    assert "claude" in data


def test_extract_url_invalid_url(client):
    """POST /api/extract/url with non-Instagram URL returns 422."""
    resp = client.post("/api/extract/url", json={"url": "https://twitter.com/foo"})
    assert resp.status_code == 422


def test_extract_url_missing_body(client):
    """POST /api/extract/url with no URL returns 422."""
    resp = client.post("/api/extract/url", json={})
    assert resp.status_code == 422


def test_extract_url_empty_url(client):
    """POST /api/extract/url with empty URL returns 422."""
    resp = client.post("/api/extract/url", json={"url": ""})
    assert resp.status_code == 422


def test_extract_images_no_files(client):
    """POST /api/extract/images with no files returns 422."""
    resp = client.post("/api/extract/images")
    assert resp.status_code == 422


def test_extract_images_too_many(client):
    """POST /api/extract/images with >10 files returns 422."""
    files = [
        ("images", (f"img{i}.png", io.BytesIO(b"fake"), "image/png"))
        for i in range(11)
    ]
    resp = client.post("/api/extract/images", files=files)
    assert resp.status_code == 422


def test_extract_images_wrong_type(client):
    """POST /api/extract/images with non-image file returns 422."""
    files = [("images", ("doc.pdf", io.BytesIO(b"fake"), "application/pdf"))]
    resp = client.post("/api/extract/images", files=files)
    assert resp.status_code == 422


def test_commit_empty_places(client):
    """POST /api/commit with empty places array returns 422."""
    resp = client.post("/api/commit", json={
        "source": {"type": "url", "title": "Test"},
        "places": [],
    })
    assert resp.status_code == 422


def test_commit_missing_title(client):
    """POST /api/commit with missing source.title returns 422."""
    resp = client.post("/api/commit", json={
        "source": {"type": "url"},
        "places": [{"name": "A"}],
    })
    assert resp.status_code == 422


def test_extract_url_valid(client, mocker):
    """POST /api/extract/url with valid URL returns 200 + extraction result."""
    mock_result = {
        "source": {"type": "url", "url": "https://instagram.com/p/ABC/", "account": "test", "title": "test recommendations"},
        "location": "",
        "tags": ["restaurants"],
        "places": [{"name": "Place A", "handle": "placea", "description": "", "neighborhood": ""}],
    }
    mocker.patch(
        "main.extract_from_url",
        return_value=_mock_extraction_result(mock_result),
    )
    resp = client.post("/api/extract/url", json={"url": "https://instagram.com/p/ABC123/"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["places"]) == 1


def test_extract_images_valid(client, mocker):
    """POST /api/extract/images with images returns 200 + extraction result."""
    mock_result = {
        "source": {"type": "screenshots", "account": "test", "title": "test recommendations"},
        "location": "Paris",
        "tags": ["paris", "restaurants"],
        "places": [{"name": "Place A", "handle": "placea", "description": "", "neighborhood": ""}],
    }
    mocker.patch(
        "main.extract_from_images",
        return_value=_mock_extraction_result(mock_result),
    )
    files = [("images", ("test.png", io.BytesIO(b"fake-png"), "image/png"))]
    resp = client.post("/api/extract/images", files=files)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["places"]) == 1


def test_commit_valid(client, mocker):
    """POST /api/commit with valid data returns 200 + PR URL."""
    from models import CommitResponse

    mocker.patch(
        "main.create_pr",
        return_value=CommitResponse(
            pr_url="https://github.com/user/repo/pull/1",
            files_created=["References/Test.md"],
            files_skipped=[],
        ),
    )
    resp = client.post("/api/commit", json={
        "source": {"type": "url", "title": "Test Recs", "account": "test"},
        "location": "Paris",
        "tags": ["paris", "restaurants"],
        "places": [{"name": "Place A", "handle": "placea"}],
    })
    assert resp.status_code == 200
    assert "pull/1" in resp.json()["pr_url"]


def test_check_duplicates_endpoint(client, mocker):
    """POST /api/check-duplicates returns duplicate info for each place."""
    from models import DuplicateCheckResponse, DuplicateInfo

    mocker.patch(
        "main.check_duplicates",
        return_value=DuplicateCheckResponse(
            places=[
                DuplicateInfo(name="Royal Garden", status="in_vault", existing_file="Royal Garden.md"),
                DuplicateInfo(name="New Place", status="new"),
            ],
            overview=DuplicateInfo(name="Test Recs", status="new"),
        ),
    )
    resp = client.post("/api/check-duplicates", json={
        "place_names": ["Royal Garden", "New Place"],
        "overview_title": "Test Recs",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["places"]) == 2
    assert data["places"][0]["status"] == "in_vault"
    assert data["overview"]["status"] == "new"


def test_commit_with_category(client, mocker):
    """POST /api/commit should accept and forward category field."""
    from models import CommitResponse

    mocker.patch(
        "main.create_pr",
        return_value=CommitResponse(
            pr_url="https://github.com/user/repo/pull/2",
            files_created=["References/Test.md"],
            files_skipped=[],
        ),
    )
    resp = client.post("/api/commit", json={
        "source": {"type": "url", "title": "Test Recs", "account": "test"},
        "location": "Paris",
        "tags": ["paris"],
        "places": [{"name": "Place A"}],
        "category": "Hotels",
    })
    assert resp.status_code == 200


def _mock_extraction_result(data: dict):
    from models import ExtractionResult
    return ExtractionResult(**data)
