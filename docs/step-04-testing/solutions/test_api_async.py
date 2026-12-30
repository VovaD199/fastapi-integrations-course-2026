"""Reference asynchronous tests. Open after task 4.8."""

import asyncio
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from integration_platform.documents.repository import InMemoryDocumentRepository, get_repository
from integration_platform.documents.schemas import DocumentOut
from integration_platform.main import create_app

pytestmark = pytest.mark.anyio  # every test in this file is asynchronous

WAITERS = 5


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class MeetingRepository(InMemoryDocumentRepository):
    """Every request waits here until all of them have arrived."""

    def __init__(self) -> None:
        super().__init__()
        self.everyone_is_here = asyncio.Barrier(WAITERS)

    async def get(self, document_id: int) -> DocumentOut | None:
        await self.everyone_is_here.wait()
        return await super().get(document_id)


@pytest.fixture
async def api(auth_headers: dict[str, str]) -> AsyncIterator[AsyncClient]:
    app = create_app()
    repository = MeetingRepository()
    app.dependency_overrides[get_repository] = lambda: repository
    async with (
        app.router.lifespan_context(app),  # ASGITransport does not run it
        AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test", headers=auth_headers
        ) as client,
    ):
        yield client


async def test_health_needs_lifespan(api: AsyncClient) -> None:
    response = await api.get("/health")
    assert response.json()["started_at"]


async def test_requests_do_not_wait_for_each_other(api: AsyncClient) -> None:
    async with asyncio.timeout(2):  # one by one they would wait forever
        responses = await asyncio.gather(*(api.get("/api/v1/documents/2") for _ in range(WAITERS)))
    assert [r.json()["number"] for r in responses] == ["ПН-77"] * WAITERS
