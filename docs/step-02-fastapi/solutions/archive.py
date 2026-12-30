"""Learning example of step 2: one document service in a single file."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

SECRET = "demo-secret-demo-secret-demo-secret!"  # demo only: real secrets live in .env
USERS = {"analyst": "demo-password"}
DOCUMENTS = {
    1: {"number": "РН-000125", "tax_id": "00123458", "total": "1200.00"},
    2: {"number": "ПН-77", "tax_id": "31234562", "total": "18540.00"},
}


# --- Section 4: lifespan and storage ---


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.started_at = datetime.now(UTC)
    yield


app = FastAPI(lifespan=lifespan)


class MemoryRepository:
    async def get(self, document_id: int) -> dict | None:
        return DOCUMENTS.get(document_id)


def get_repository() -> MemoryRepository:
    return MemoryRepository()


# --- Section 5: one format for all errors ---


class NotFoundError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict] = []


class ErrorResponse(BaseModel):
    error: ErrorBody


def error_response(
    status: int, code: str, message: str, details: list | None = None, headers: dict | None = None
) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details or []))
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


def documented(*statuses: int) -> dict:
    """Describe error responses in OpenAPI: handlers alone do not change the schema."""
    return {status: {"model": ErrorResponse} for status in statuses}


@app.exception_handler(NotFoundError)
async def handle_not_found(request: Request, exc: NotFoundError) -> JSONResponse:
    return error_response(404, "not_found", exc.message)


@app.exception_handler(StarletteHTTPException)
async def handle_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = {401: "unauthorized", 404: "not_found"}.get(exc.status_code, "http_error")
    return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {"field": ".".join(str(part) for part in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
    return error_response(422, "validation_error", "Request is not valid", details)


@app.exception_handler(Exception)
async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    return error_response(500, "internal_error", "Internal server error")


# --- Section 6: token ---

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/token")


def create_token(username: str) -> str:
    payload = {"sub": username, "exp": datetime.now(UTC) + timedelta(minutes=30)}
    return jwt.encode(payload, SECRET, algorithm="HS256")


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> str:
    try:
        payload = jwt.decode(
            token, SECRET, algorithms=["HS256"], options={"require": ["exp", "sub"]}
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return payload["sub"]


@app.post("/token", responses=documented(401, 422))
async def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    # Demo only: real services store password hashes, e.g. Argon2id (section 9).
    if USERS.get(form.username) != form.password:
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"access_token": create_token(form.username), "token_type": "bearer"}


# --- Endpoints ---


@app.get("/health")
async def health(request: Request):
    return {"status": "ok", "started_at": request.app.state.started_at}


@app.get("/documents/{document_id}", responses=documented(401, 404, 422))
async def get_document(
    document_id: int,
    user: Annotated[str, Depends(get_current_user)],
    repo: Annotated[MemoryRepository, Depends(get_repository)],
):
    document = await repo.get(document_id)
    if document is None:
        raise NotFoundError(f"Document {document_id} not found")
    return document
