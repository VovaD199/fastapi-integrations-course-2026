import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client() -> TestClient:
    # Imported here, so that unit tests of types and models run even if the app cannot start.
    from integration_platform.main import create_app

    # `with` runs the lifespan (startup/shutdown), like a real server.
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def auth_headers() -> dict[str, str]:
    from integration_platform.core import create_access_token, get_settings

    token = create_access_token("analyst", get_settings())
    return {"Authorization": f"Bearer {token}"}


TESTDATA = Path(__file__).resolve().parents[1] / "testdata"


@pytest.fixture(scope="session")
def testdata() -> Path:
    """Shared synthetic data set (see testdata/README.md)."""
    return TESTDATA


def load_json(relative_path: str) -> Any:
    return json.loads((TESTDATA / relative_path).read_text(encoding="utf-8"))
