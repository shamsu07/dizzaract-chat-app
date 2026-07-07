from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.core.security import verify_password
from app.db.session import AsyncSessionLocal
from app.main import app
from app.repositories.users import get_user_by_email


def unique_email() -> str:
    return f"user-{uuid4()}@example.com"


async def test_signup_creates_user_and_returns_tokens() -> None:
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/auth/signup",
            json={
                "email": unique_email(),
                "password": "correct-horse-battery-staple",
            },
        )

    assert response.status_code == 201
    body = response.json()

    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["access_token"]
    assert body["refresh_token"]


async def test_signup_rejects_duplicate_email() -> None:
    email = unique_email()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        first_response = await client.post(
            "/auth/signup",
            json={"email": email, "password": "correct-horse-battery-staple"},
        )
        second_response = await client.post(
            "/auth/signup",
            json={"email": email, "password": "correct-horse-battery-staple"},
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert second_response.json()["detail"]["code"] == "email_already_registered"


async def test_login_returns_tokens_for_valid_credentials() -> None:
    email = unique_email()
    password = "correct-horse-battery-staple"
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        signup_response = await client.post(
            "/auth/signup",
            json={"email": email, "password": password},
        )
        login_response = await client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )

    assert signup_response.status_code == 201
    assert login_response.status_code == 200

    body = login_response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"


async def test_login_rejects_invalid_credentials() -> None:
    email = unique_email()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        signup_response = await client.post(
            "/auth/signup",
            json={"email": email, "password": "correct-horse-battery-staple"},
        )
        login_response = await client.post(
            "/auth/login",
            json={"email": email, "password": "wrong-password"},
        )

    assert signup_response.status_code == 201
    assert login_response.status_code == 401
    assert login_response.json()["detail"]["code"] == "invalid_credentials"


async def test_refresh_returns_new_access_token() -> None:
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        signup_response = await client.post(
            "/auth/signup",
            json={
                "email": unique_email(),
                "password": "correct-horse-battery-staple",
            },
        )
        refresh_token = signup_response.json()["refresh_token"]

        refresh_response = await client.post(
            "/auth/refresh",
            json={"refresh_token": refresh_token},
        )

    assert signup_response.status_code == 201
    assert refresh_response.status_code == 200

    body = refresh_response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert "refresh_token" not in body


async def test_refresh_rejects_invalid_token() -> None:
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/auth/refresh",
            json={"refresh_token": "not-a-real-refresh-token"},
        )

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_refresh_token"


async def test_signup_stores_password_hash_not_plaintext() -> None:
    email = unique_email()
    password = "correct-horse-battery-staple"
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/auth/signup",
            json={"email": email, "password": password},
        )

    assert response.status_code == 201

    async with AsyncSessionLocal() as session:
        user = await get_user_by_email(session, email)

    assert user is not None
    assert user.password_hash != password
    assert verify_password(password, user.password_hash)
