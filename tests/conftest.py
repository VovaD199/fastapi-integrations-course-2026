import pytest
from fastapi.testclient import TestClient

from integration_platform.core import create_access_token, get_settings
from integration_platform.main import create_app


@pytest.fixture
def client() -> TestClient:
    # `with` runs the lifespan (startup/shutdown), like a real server.
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def auth_headers() -> dict[str, str]:
    token = create_access_token("analyst", get_settings())
    return {"Authorization": f"Bearer {token}"}
