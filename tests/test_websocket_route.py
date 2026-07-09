import uuid
from datetime import UTC, datetime
from typing import cast

import pytest
from fastapi.testclient import TestClient

import app.api.routes.websocket as websocket_route
from app.main import app
from app.models.message import Message
from app.websocket.manager import ConnectionManager
from app.websocket.pubsub import redis_broadcaster


class FakeUser:
    def __init__(self, user_id: uuid.UUID) -> None:
        self.id = user_id


def make_message(
    *,
    conversation_id: uuid.UUID,
    sender_id: uuid.UUID | None,
    role: str,
    content: str,
) -> Message:
    return Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        sender_id=sender_id,
        role=role,
        content=content,
        created_at=datetime.now(UTC),
    )


def assert_message_event(
    event: dict[str, object],
    *,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
) -> None:
    assert event["type"] == "message.created"
    assert event["conversation_id"] == str(conversation_id)
    assert event["message_id"]
    assert event["role"] == role
    assert event["content"] == content
    assert event["created_at"]


def test_websocket_message_send_broadcasts_user_and_assistant_events_through_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    manager = ConnectionManager()

    created_user_messages: list[str] = []
    created_assistant_replies: list[str] = []

    async def noop_start() -> None:
        return None

    async def noop_stop() -> None:
        return None

    async def authenticate_user(*args: object, **kwargs: object) -> FakeUser:
        return FakeUser(user_id)

    async def ensure_access(*args: object, **kwargs: object) -> None:
        return None

    async def create_user_message(*args: object, **kwargs: object) -> Message:
        content = str(kwargs["content"])
        created_user_messages.append(content)

        return make_message(
            conversation_id=conversation_id,
            sender_id=user_id,
            role="user",
            content=content,
        )

    async def create_assistant_reply(*args: object, **kwargs: object) -> Message:
        user_content = str(kwargs["user_content"])
        created_assistant_replies.append(user_content)

        return make_message(
            conversation_id=conversation_id,
            sender_id=None,
            role="assistant",
            content=f"Mock assistant reply: {user_content}",
        )

    async def publish_to_local_connections(
        publish_conversation_id: uuid.UUID,
        payload: dict[str, object],
    ) -> None:
        await manager.broadcast(publish_conversation_id, payload)

    monkeypatch.setattr(redis_broadcaster, "start", noop_start)
    monkeypatch.setattr(redis_broadcaster, "stop", noop_stop)
    monkeypatch.setattr(redis_broadcaster, "publish", publish_to_local_connections)

    monkeypatch.setattr(websocket_route, "connection_manager", manager)
    monkeypatch.setattr(websocket_route, "authenticate_websocket_user", authenticate_user)
    monkeypatch.setattr(websocket_route, "ensure_conversation_access", ensure_access)
    monkeypatch.setattr(websocket_route, "create_user_message", create_user_message)
    monkeypatch.setattr(websocket_route, "create_assistant_reply", create_assistant_reply)

    with TestClient(app) as client:
        socket_url = f"/ws/conversations/{conversation_id}?token=test-token"

        with (
            client.websocket_connect(socket_url) as sender_socket,
            client.websocket_connect(socket_url) as receiver_socket,
        ):
            assert sender_socket.receive_json() == {
                "type": "connection.accepted",
                "conversation_id": str(conversation_id),
            }
            assert receiver_socket.receive_json() == {
                "type": "connection.accepted",
                "conversation_id": str(conversation_id),
            }

            sender_socket.send_json(
                {
                    "type": "message.send",
                    "content": "Hello from route test",
                }
            )

            receiver_user_event = cast(dict[str, object], receiver_socket.receive_json())
            receiver_assistant_event = cast(dict[str, object], receiver_socket.receive_json())

            sender_user_event = cast(dict[str, object], sender_socket.receive_json())
            sender_assistant_event = cast(dict[str, object], sender_socket.receive_json())

    for event in (receiver_user_event, sender_user_event):
        assert_message_event(
            event,
            conversation_id=conversation_id,
            role="user",
            content="Hello from route test",
        )

    for event in (receiver_assistant_event, sender_assistant_event):
        assert_message_event(
            event,
            conversation_id=conversation_id,
            role="assistant",
            content="Mock assistant reply: Hello from route test",
        )

    assert created_user_messages == ["Hello from route test"]
    assert created_assistant_replies == ["Hello from route test"]
