from datetime import timedelta
from typing import cast
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient

from app.api.dependencies.auth import get_current_user
from app.core.security import create_access_token
from app.db.session import AsyncSessionLocal
from app.main import app

UNAUTHORIZED_DETAIL = {
    "code": "unauthorized",
    "message": "Missing or invalid access token",
}


def assert_unauthorized(exc: HTTPException) -> None:
    assert exc.status_code == 401
    assert cast(dict[str, str], exc.detail) == UNAUTHORIZED_DETAIL


def bearer_credentials(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


async def signup_and_get_access_token(email: str) -> str:
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/auth/signup",
            json={
                "email": email,
                "password": "correct-horse-battery-staple",
            },
        )

    assert response.status_code == 201
    return str(response.json()["access_token"])


async def test_get_current_user_returns_user_for_valid_token() -> None:
    email = f"user-{uuid4()}@example.com"
    token = await signup_and_get_access_token(email)

    async with AsyncSessionLocal() as session:
        user = await get_current_user(bearer_credentials(token), session)

    assert user.email == email


async def test_get_current_user_rejects_missing_token() -> None:
    async with AsyncSessionLocal() as session:
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(None, session)

    assert_unauthorized(exc_info.value)


async def test_get_current_user_rejects_invalid_token() -> None:
    async with AsyncSessionLocal() as session:
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(bearer_credentials("not-a-valid-token"), session)

    assert_unauthorized(exc_info.value)


async def test_get_current_user_rejects_expired_token() -> None:
    token = create_access_token(str(uuid4()), expires_delta=timedelta(seconds=-1))

    async with AsyncSessionLocal() as session:
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(bearer_credentials(token), session)

    assert_unauthorized(exc_info.value)


async def test_get_current_user_rejects_token_for_unknown_user() -> None:
    token = create_access_token(str(uuid4()))

    async with AsyncSessionLocal() as session:
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(bearer_credentials(token), session)

    assert_unauthorized(exc_info.value)
