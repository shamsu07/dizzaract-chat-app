from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.main import app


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


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_create_conversation_requires_auth() -> None:
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/conversations", json={"title": "My chat"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "unauthorized"


async def test_create_conversation() -> None:
    token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/conversations",
            json={"title": "My chat"},
            headers=auth_headers(token),
        )

    assert response.status_code == 201
    body = response.json()
    assert body["id"]
    assert body["title"] == "My chat"
    assert body["created_at"]
    assert body["updated_at"]


async def test_list_conversations_only_returns_current_users_conversations() -> None:
    first_token = await signup_and_get_token()
    second_token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        first_response = await client.post(
            "/conversations",
            json={"title": "First user's chat"},
            headers=auth_headers(first_token),
        )
        second_response = await client.post(
            "/conversations",
            json={"title": "Second user's chat"},
            headers=auth_headers(second_token),
        )
        list_response = await client.get(
            "/conversations",
            headers=auth_headers(first_token),
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert list_response.status_code == 200

    conversations = list_response.json()
    assert len(conversations) == 1
    assert conversations[0]["title"] == "First user's chat"


async def test_rename_conversation() -> None:
    token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        create_response = await client.post(
            "/conversations",
            json={"title": "Old title"},
            headers=auth_headers(token),
        )
        conversation_id = create_response.json()["id"]

        rename_response = await client.patch(
            f"/conversations/{conversation_id}",
            json={"title": "New title"},
            headers=auth_headers(token),
        )

    assert create_response.status_code == 201
    assert rename_response.status_code == 200
    assert rename_response.json()["title"] == "New title"


async def test_user_cannot_rename_another_users_conversation() -> None:
    owner_token = await signup_and_get_token()
    other_token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        create_response = await client.post(
            "/conversations",
            json={"title": "Private chat"},
            headers=auth_headers(owner_token),
        )
        conversation_id = create_response.json()["id"]

        rename_response = await client.patch(
            f"/conversations/{conversation_id}",
            json={"title": "Stolen title"},
            headers=auth_headers(other_token),
        )

    assert create_response.status_code == 201
    assert rename_response.status_code == 404
    assert rename_response.json()["detail"]["code"] == "conversation_not_found"


async def test_delete_conversation() -> None:
    token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        create_response = await client.post(
            "/conversations",
            json={"title": "Disposable chat"},
            headers=auth_headers(token),
        )
        conversation_id = create_response.json()["id"]

        delete_response = await client.delete(
            f"/conversations/{conversation_id}",
            headers=auth_headers(token),
        )
        list_response = await client.get("/conversations", headers=auth_headers(token))

    assert create_response.status_code == 201
    assert delete_response.status_code == 204
    assert list_response.status_code == 200
    assert list_response.json() == []


async def test_message_history_returns_empty_page_for_new_conversation() -> None:
    token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        create_response = await client.post(
            "/conversations",
            json={"title": "History chat"},
            headers=auth_headers(token),
        )
        conversation_id = create_response.json()["id"]

        history_response = await client.get(
            f"/conversations/{conversation_id}/messages?limit=25&offset=0",
            headers=auth_headers(token),
        )

    assert create_response.status_code == 201
    assert history_response.status_code == 200
    assert history_response.json() == {"items": [], "limit": 25, "offset": 0}


async def test_user_cannot_fetch_another_users_message_history() -> None:
    owner_token = await signup_and_get_token()
    other_token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        create_response = await client.post(
            "/conversations",
            json={"title": "Private history"},
            headers=auth_headers(owner_token),
        )
        conversation_id = create_response.json()["id"]

        history_response = await client.get(
            f"/conversations/{conversation_id}/messages",
            headers=auth_headers(other_token),
        )

    assert create_response.status_code == 201
    assert history_response.status_code == 404
    assert history_response.json()["detail"]["code"] == "conversation_not_found"


async def test_user_cannot_delete_another_users_conversation() -> None:
    owner_token = await signup_and_get_token()
    other_token = await signup_and_get_token()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        create_response = await client.post(
            "/conversations",
            json={"title": "Private chat"},
            headers=auth_headers(owner_token),
        )
        conversation_id = create_response.json()["id"]

        delete_response = await client.delete(
            f"/conversations/{conversation_id}",
            headers=auth_headers(other_token),
        )

    assert create_response.status_code == 201
    assert delete_response.status_code == 404
    assert delete_response.json()["detail"]["code"] == "conversation_not_found"
