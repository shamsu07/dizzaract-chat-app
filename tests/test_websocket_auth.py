from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.db.session import AsyncSessionLocal
from app.main import app
from app.websocket.auth import (
    WebSocketAuthError,
    authenticate_websocket_user,
    ensure_conversation_access,
)


async def signup_and_get_token() -> str:
    email = f"user-{uuid4()}@example.com"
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


async def create_conversation(token: str) -> str:
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/conversations",
            json={"title": "Socket chat"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 201
    return str(response.json()["id"])


async def test_authenticate_websocket_user_accepts_valid_token() -> None:
    token = await signup_and_get_token()

    async with AsyncSessionLocal() as session:
        user = await authenticate_websocket_user(session, token=token)

    assert str(user.id)


async def test_authenticate_websocket_user_rejects_missing_token() -> None:
    async with AsyncSessionLocal() as session:
        with pytest.raises(WebSocketAuthError):
            await authenticate_websocket_user(session, token=None)


async def test_authenticate_websocket_user_rejects_invalid_token() -> None:
    async with AsyncSessionLocal() as session:
        with pytest.raises(WebSocketAuthError):
            await authenticate_websocket_user(session, token="not-a-token")


async def test_authenticate_websocket_user_rejects_expired_token() -> None:
    token = create_access_token(str(uuid4()), expires_delta=timedelta(seconds=-1))

    async with AsyncSessionLocal() as session:
        with pytest.raises(WebSocketAuthError):
            await authenticate_websocket_user(session, token=token)


async def test_authenticate_websocket_user_rejects_unknown_user() -> None:
    token = create_access_token(str(uuid4()))

    async with AsyncSessionLocal() as session:
        with pytest.raises(WebSocketAuthError):
            await authenticate_websocket_user(session, token=token)


async def test_ensure_conversation_access_accepts_owner() -> None:
    token = await signup_and_get_token()
    conversation_id = await create_conversation(token)

    async with AsyncSessionLocal() as session:
        user = await authenticate_websocket_user(session, token=token)
        await ensure_conversation_access(
            session,
            user_id=user.id,
            conversation_id=UUID(conversation_id),
        )


async def test_ensure_conversation_access_rejects_non_owner() -> None:
    owner_token = await signup_and_get_token()
    other_token = await signup_and_get_token()
    conversation_id = await create_conversation(owner_token)

    async with AsyncSessionLocal() as session:
        other_user = await authenticate_websocket_user(session, token=other_token)
        with pytest.raises(WebSocketAuthError):
            await ensure_conversation_access(
                session,
                user_id=other_user.id,
                conversation_id=UUID(conversation_id),
            )
