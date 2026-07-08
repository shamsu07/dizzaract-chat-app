from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient

from app.core.security import get_access_token_subject
from app.db.session import AsyncSessionLocal
from app.main import app
from app.repositories.messages import list_messages_for_conversation
from app.services.messages import create_assistant_reply, create_user_message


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
            json={"title": "Message chat"},
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 201
    return str(response.json()["id"])


async def test_create_user_message_persists_message() -> None:
    token = await signup_and_get_token()
    user_id = UUID(get_access_token_subject(token))
    conversation_id = UUID(await create_conversation(token))

    async with AsyncSessionLocal() as session:
        user_message = await create_user_message(
            session,
            conversation_id=conversation_id,
            sender_id=user_id,
            content="Hello",
        )

    assert user_message.role == "user"
    assert user_message.content == "Hello"
    assert user_message.sender_id == user_id

    async with AsyncSessionLocal() as session:
        messages = await list_messages_for_conversation(
            session,
            conversation_id=conversation_id,
            limit=10,
            offset=0,
        )

    assert len(messages) == 1
    assert messages[0].id == user_message.id


async def test_create_assistant_reply_persists_message() -> None:
    token = await signup_and_get_token()
    conversation_id = UUID(await create_conversation(token))

    async with AsyncSessionLocal() as session:
        assistant_message = await create_assistant_reply(
            session,
            conversation_id=conversation_id,
            user_content="Hello",
        )

    assert assistant_message.role == "assistant"
    assert assistant_message.sender_id is None
    assert assistant_message.content == "Mock assistant reply: Hello"
