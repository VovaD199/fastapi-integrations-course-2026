"""Step 2: API endpoints, the single error format and JWT authentication."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from integration_platform.core import create_access_token, get_settings
from integration_platform.documents.schemas import DocumentOut


def assert_error(response, status_code: int, code: str) -> dict:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]
    return body["error"]


# --- health -------------------------------------------------------------------


def test_health_is_public(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "0.1.0"


def test_openapi_lists_versioned_paths(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/documents" in paths
    assert "/api/v1/sync/{source}" in paths


def test_openapi_describes_our_422_format(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    schema = spec["paths"]["/api/v1/documents"]["get"]["responses"]["422"]["content"]
    assert schema["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")
    assert "HTTPValidationError" not in spec["components"]["schemas"]
    login = spec["paths"]["/api/v1/auth/token"]["post"]["responses"]
    assert login["401"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")


# --- auth ---------------------------------------------------------------------


def test_login_returns_bearer_token(client: TestClient) -> None:
    settings = get_settings()
    response = client.post(
        "/api/v1/auth/token",
        data={
            "username": settings.demo_username,
            "password": settings.demo_password.get_secret_value(),
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60


def test_login_with_wrong_password(client: TestClient) -> None:
    response = client.post("/api/v1/auth/token", data={"username": "analyst", "password": "nope"})
    assert_error(response, 401, "unauthorized")
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("field", ["username", "password"])
def test_login_with_cyrillic_is_401_not_500(client: TestClient, field: str) -> None:
    data = {"username": "analyst", "password": "nope"} | {field: "аналітик"}
    assert_error(client.post("/api/v1/auth/token", data=data), 401, "unauthorized")


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer not-a-jwt"},
        {"Authorization": "Basic YW5hbHlzdDpwYXNz"},
    ],
    ids=["no-token", "garbage-token", "wrong-scheme"],
)
def test_protected_endpoint_rejects_bad_auth(client: TestClient, headers: dict) -> None:
    assert_error(client.get("/api/v1/documents", headers=headers), 401, "unauthorized")


def test_expired_token_is_rejected(client: TestClient) -> None:
    long_ago = datetime.now(UTC) - timedelta(hours=2)
    token = create_access_token("analyst", get_settings(), now=long_ago)
    response = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {token}"})
    error = assert_error(response, 401, "unauthorized")
    assert "expired" in error["message"].lower()


@pytest.mark.parametrize(
    ("key", "algorithm", "claims"),
    [
        ("someone-else-secret-someone-else-secret", "HS256", {"sub": "analyst", "exp": 2**31}),
        (None, "none", {"sub": "analyst", "exp": 2**31}),
        ("ours", "HS256", {"sub": "analyst"}),
        ("ours", "HS256", {"exp": 2**31}),
    ],
    ids=["foreign-signature", "alg-none", "no-exp", "no-sub"],
)
def test_forged_token_is_rejected(
    client: TestClient, key: str | None, algorithm: str, claims: dict
) -> None:
    if key == "ours":
        key = get_settings().jwt_secret_key.get_secret_value()
    token = jwt.encode(claims, key, algorithm=algorithm)
    response = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {token}"})
    assert_error(response, 401, "unauthorized")


# --- documents ----------------------------------------------------------------


def test_list_documents(client: TestClient, auth_headers: dict) -> None:
    body = client.get("/api/v1/documents", headers=auth_headers).json()
    assert body["total"] == 3
    assert len(body["items"]) == 3
    first = body["items"][0]
    assert first["counterparty_tax_id"] == "00123458"  # leading zeros survive
    assert first["total"] == "1200.00"  # Decimal is sent as a string, not a float


def test_list_documents_filter_and_pagination(client: TestClient, auth_headers: dict) -> None:
    body = client.get(
        "/api/v1/documents", params={"status": "validated", "limit": 1}, headers=auth_headers
    ).json()
    assert body["total"] == 1
    assert [d["status"] for d in body["items"]] == ["validated"]


def test_list_documents_invalid_limit(client: TestClient, auth_headers: dict) -> None:
    response = client.get("/api/v1/documents", params={"limit": 0}, headers=auth_headers)
    error = assert_error(response, 422, "validation_error")
    assert error["details"][0]["field"] == "query.limit"


def test_get_document(client: TestClient, auth_headers: dict) -> None:
    body = client.get("/api/v1/documents/2", headers=auth_headers).json()
    assert body["number"] == "ПН-77"


def test_get_missing_document(client: TestClient, auth_headers: dict) -> None:
    response = client.get("/api/v1/documents/999", headers=auth_headers)
    error = assert_error(response, 404, "not_found")
    assert error["message"] == "Document 999 not found"


def test_unknown_route_uses_error_format(client: TestClient) -> None:
    assert_error(client.get("/api/v1/nope"), 404, "not_found")


def test_document_of_sole_proprietor() -> None:
    document = DocumentOut(
        id=4,
        source="vchasno",
        number="РН-000131",
        doc_date="2026-12-03",
        counterparty_tax_id="3124567896",  # РНОКПП, 10 digits
        total="500.00",
        status="validated",
    )
    assert document.counterparty_tax_id == "3124567896"


# --- sync ---------------------------------------------------------------------


def test_start_sync_accepted(client: TestClient, auth_headers: dict) -> None:
    response = client.post("/api/v1/sync/vchasno", headers=auth_headers)
    assert response.status_code == 202
    body = response.json()
    assert body["source"] == "vchasno"
    assert body["status"] == "queued"
    assert body["requested_by"] == "analyst"


def test_start_sync_unknown_source(client: TestClient, auth_headers: dict) -> None:
    response = client.post("/api/v1/sync/sap", headers=auth_headers)
    error = assert_error(response, 422, "validation_error")
    assert error["details"][0]["field"] == "path.source"
