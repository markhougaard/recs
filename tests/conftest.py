import json
import os
import sys
from pathlib import Path

import pytest

# Add backend to path so imports work
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def load_fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def load_fixture_json(name: str) -> dict:
    return json.loads(load_fixture(name))


def load_fixture_as_extraction_result(name: str):
    from models import ExtractionResult

    return ExtractionResult(**load_fixture_json(name))


def ollama_available() -> bool:
    try:
        import httpx

        r = httpx.get(
            os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/tags",
            timeout=3,
        )
        return r.status_code == 200
    except Exception:
        return False


def anthropic_key_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def github_token_available() -> bool:
    return bool(os.environ.get("GITHUB_TOKEN"))
