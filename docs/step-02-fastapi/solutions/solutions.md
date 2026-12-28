# Крок 2. Розв'язки вправ

## Вправа 1

`documents/repository.py`:

```python
async def list(
    self, status: DocumentStatus | None, source: SourceSystem | None, limit: int, offset: int
) -> tuple[list[DocumentOut], int]:
    rows = [
        d
        for d in self._documents
        if (status is None or d.status == status) and (source is None or d.source == source)
    ]
    return rows[offset : offset + limit], len(rows)
```

`documents/router.py`:

```python
@router.get("", response_model=DocumentList)
async def list_documents(
    user: CurrentUser,
    repo: Repository,
    status: DocumentStatus | None = None,
    source: SourceSystem | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentList:
    items, total = await repo.list(status, source, limit, offset)
    return DocumentList(items=items, total=total, limit=limit, offset=offset)
```

Тест:

```python
def test_filter_by_source(client, auth_headers):
    body = client.get(
        "/api/v1/documents", params={"source": "vchasno"}, headers=auth_headers
    ).json()
    assert body["total"] == 1
    params = {"source": "erp_1c", "status": "validated"}
    assert client.get("/api/v1/documents", params=params, headers=auth_headers).json()["total"] == 0
```

Про тип: перелік джерел спільний для всіх модулів, тому він лежить у `contracts`. В обох файлах додайте `from integration_platform.contracts import SourceSystem`. Зі `str` запит `?source=vchasnoo` мовчки повернув би порожній список, а `SourceSystem` дає 422 з переліком дозволених значень.

## Вправа 2

`core/security.py`:

```python
@auth_router.get("/me", response_model=User)
async def read_me(user: CurrentUser) -> User:
    return user
```

Тести:

```python
def test_me(client, auth_headers):
    assert client.get("/api/v1/auth/me", headers=auth_headers).json() == {"username": "analyst"}


def test_me_requires_token(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
```

## Вправа 3

`core/errors.py`:

```python
class SourceUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "source_unavailable"
```

Додайте `SourceUnavailableError` в імпорт і `__all__` у `core/__init__.py`.

`ingestion/router.py`:

```python
from integration_platform.core import CurrentUser, ErrorResponse, SourceUnavailableError

UNAVAILABLE = {Source.MEDOC}


@router.post("/{source}", status_code=status.HTTP_202_ACCEPTED, response_model=SyncAccepted)
async def start_sync(source: Source, user: CurrentUser) -> SyncAccepted:
    if source in UNAVAILABLE:
        raise SourceUnavailableError(
            f"Source {source} is not available yet", details=[{"source": source.value}]
        )
    return SyncAccepted(job_id=uuid4(), source=source, requested_by=user.username)
```

Тест:

```python
def test_sync_medoc_unavailable(client, auth_headers):
    response = client.post("/api/v1/sync/medoc", headers=auth_headers)
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "source_unavailable"
    assert error["details"] == [{"source": "medoc"}]
```

## Вправа 4

`get_repository` не експортується з `documents`, а тест — не модуль платформи, тож може імпортувати внутрішній файл. Але чистіше додати його до публічного інтерфейсу: `documents/__init__.py` → `__all__ = ["get_repository", "router"]`.

```python
from fastapi.testclient import TestClient

from integration_platform.documents import get_repository
from integration_platform.documents.repository import InMemoryDocumentRepository
from integration_platform.main import create_app


def test_empty_repository(auth_headers):
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: InMemoryDocumentRepository(documents=[])
    with TestClient(app) as client:
        body = client.get("/api/v1/documents", headers=auth_headers).json()
    assert body == {"items": [], "total": 0, "limit": 20, "offset": 0}
```

Кожен тест створює свій `create_app()`, тому підміна не впливає на інші тести. Якщо використовуєте спільний застосунок, після тесту викличте `app.dependency_overrides.clear()`.
