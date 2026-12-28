"""FastAPI application: the composition root that wires modules together.

Run locally:

    uv run uvicorn integration_platform.main:app --reload
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI, Request
from pydantic import BaseModel

from integration_platform import __version__
from integration_platform.core import (
    ErrorResponse,
    auth_router,
    get_settings,
    register_error_handlers,
)
from integration_platform.documents import router as documents_router
from integration_platform.ingestion import router as sync_router

logger = logging.getLogger("integration_platform")


class Health(BaseModel):
    status: str
    version: str
    started_at: datetime


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup: later steps open DB pools, HTTP clients and the ARQ connection here.
    app.state.started_at = datetime.now(UTC)
    logger.info("integration_platform %s started", __version__)
    yield
    # Shutdown: and close them here.
    logger.info("integration_platform stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=__version__, lifespan=lifespan)
    register_error_handlers(app)

    @app.get("/health", response_model=Health, tags=["health"])
    async def health(request: Request) -> Health:
        return Health(status="ok", version=__version__, started_at=request.app.state.started_at)

    # Without this OpenAPI would promise FastAPI's own 422 format instead of ours.
    api_v1 = APIRouter(prefix="/api/v1", responses={422: {"model": ErrorResponse}})
    api_v1.include_router(auth_router)
    api_v1.include_router(documents_router)
    api_v1.include_router(sync_router)
    app.include_router(api_v1)
    return app


app = create_app()
