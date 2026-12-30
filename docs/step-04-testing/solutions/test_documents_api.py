"""Reference tests for GET /documents on our own data. Open after task 4.7."""

from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from integration_platform.documents.repository import InMemoryDocumentRepository, get_repository
from integration_platform.documents.schemas import DocumentOut
from integration_platform.main import create_app

URL = "/api/v1/documents"


def document(number: int, status: str = "validated") -> DocumentOut:
    return DocumentOut(
        id=number,
        source="vchasno",
        number=f"РН-{number:06}",
        doc_date="2026-12-01",
        counterparty_tax_id="00123458",
        total="1200.00",
        status=status,
    )


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
def api(app: FastAPI, auth_headers: dict[str, str]) -> Iterator[TestClient]:
    with TestClient(app, headers=auth_headers) as client:
        yield client


@pytest.fixture
def store(app: FastAPI) -> Callable[..., None]:
    """Put exactly these documents into the storage of the application under test."""

    def put(*documents: DocumentOut) -> None:
        repository = InMemoryDocumentRepository(list(documents))
        app.dependency_overrides[get_repository] = lambda: repository

    return put


@pytest.mark.parametrize(
    ("offset", "ids"),
    [(0, [1, 2]), (2, [3, 4]), (4, [5]), (5, [])],
    ids=["first", "second", "last-incomplete", "beyond-the-end"],
)
def test_pages(api: TestClient, store, offset: int, ids: list[int]) -> None:
    store(*(document(n) for n in range(1, 6)))
    body = api.get(URL, params={"limit": 2, "offset": offset}).json()
    assert [d["id"] for d in body["items"]] == ids
    assert body["total"] == 5


def test_total_counts_only_the_chosen_status(api: TestClient, store) -> None:
    store(document(1), document(2, "quarantined"), document(3), document(4, "quarantined"))
    body = api.get(URL, params={"status": "quarantined", "limit": 1}).json()
    assert [d["id"] for d in body["items"]] == [2]
    assert body["total"] == 2


def test_empty_storage(api: TestClient, store) -> None:
    store()
    response = api.get(URL)
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_missing_document(api: TestClient, store) -> None:
    store(document(1))
    response = api.get(f"{URL}/2")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
