"""JWT authentication: issue a token for a user and check it on protected endpoints."""

import hmac
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel

from integration_platform.core.config import Settings, get_settings
from integration_platform.core.errors import ErrorResponse

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class User(BaseModel):
    username: str


def create_access_token(username: str, settings: Settings, now: datetime | None = None) -> str:
    issued = now or datetime.now(UTC)
    payload = {
        "sub": username,
        "iat": issued,
        "exp": issued + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(
        payload, settings.jwt_secret_key.get_secret_value(), algorithm=settings.jwt_algorithm
    )


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],  # a list: never trust the alg in the token
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise _unauthorized("Invalid token") from exc
    return User(username=payload["sub"])


CurrentUser = Annotated[User, Depends(get_current_user)]

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.post("/token", response_model=Token, responses={401: {"model": ErrorResponse}})
async def issue_token(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Token:
    # Demo user from environment. Real users and password hashing come with the database.
    # Compare bytes: compare_digest raises TypeError for non-ASCII strings such as "аналітик".
    valid_user = hmac.compare_digest(form.username.encode(), settings.demo_username.encode())
    valid_password = hmac.compare_digest(
        form.password.encode(), settings.demo_password.get_secret_value().encode()
    )
    if not (valid_user and valid_password):
        raise _unauthorized("Incorrect username or password")
    token = create_access_token(form.username, settings)
    return Token(access_token=token, expires_in=settings.access_token_expire_minutes * 60)
