import uuid
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from fastapi import WebSocket
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

import app.api.routes.websocket as websocket_route
from app.models.message import Message
from app.websocket.protocol import MessageSendPayload
from app.websocket.pubsub import redis_broadcaster


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent_payloads: list[dict[str, object]] = []

    async def send_json(self, payload: Any) -> None:
        self.sent_payloads.append(cast(dict[str, object], payload))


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


async def test_handle_message_send_returns_database_error_when_user_message_save_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fail_create_user_message(*args: object, **kwargs: object) -> Message:
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(websocket_route, "create_user_message", fail_create_user_message)

    socket = FakeWebSocket()

    await websocket_route._handle_message_send(
        cast(WebSocket, socket),
        conversation_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        message_payload=MessageSendPayload(type="message.send", content="Hello"),
    )

    assert socket.sent_payloads == [
        {
            "type": "error",
            "error": {
                "code": "database_error",
                "message": "Message could not be processed.",
            },
        }
    ]


async def test_handle_message_send_returns_broadcast_error_when_user_publish_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conversation_id = uuid.uuid4()
    user_id = uuid.uuid4()

    async def create_user_message(*args: object, **kwargs: object) -> Message:
        return make_message(
            conversation_id=conversation_id,
            sender_id=user_id,
            role="user",
            content="Hello",
        )

    async def fail_publish(*args: object, **kwargs: object) -> None:
        raise RedisError("redis down")

    monkeypatch.setattr(websocket_route, "create_user_message", create_user_message)
    monkeypatch.setattr(redis_broadcaster, "publish", fail_publish)

    socket = FakeWebSocket()

    await websocket_route._handle_message_send(
        cast(WebSocket, socket),
        conversation_id=conversation_id,
        user_id=user_id,
        message_payload=MessageSendPayload(type="message.send", content="Hello"),
    )

    assert socket.sent_payloads == [
        {
            "type": "error",
            "error": {
                "code": "broadcast_error",
                "message": "Message could not be broadcast.",
            },
        }
    ]


async def test_handle_message_send_returns_assistant_error_when_assistant_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conversation_id = uuid.uuid4()
    user_id = uuid.uuid4()

    async def create_user_message(*args: object, **kwargs: object) -> Message:
        return make_message(
            conversation_id=conversation_id,
            sender_id=user_id,
            role="user",
            content="Hello",
        )

    async def publish(*args: object, **kwargs: object) -> None:
        return None

    async def fail_create_assistant_reply(*args: object, **kwargs: object) -> Message:
        raise RuntimeError("assistant failed")

    monkeypatch.setattr(websocket_route, "create_user_message", create_user_message)
    monkeypatch.setattr(redis_broadcaster, "publish", publish)
    monkeypatch.setattr(
        websocket_route,
        "create_assistant_reply",
        fail_create_assistant_reply,
    )

    socket = FakeWebSocket()

    await websocket_route._handle_message_send(
        cast(WebSocket, socket),
        conversation_id=conversation_id,
        user_id=user_id,
        message_payload=MessageSendPayload(type="message.send", content="Hello"),
    )

    assert socket.sent_payloads == [
        {
            "type": "error",
            "error": {
                "code": "assistant_error",
                "message": "Assistant reply could not be generated.",
            },
        }
    ]


async def test_websocket_handshake_closes_cleanly_when_auth_database_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeWebSocket:
        def __init__(self) -> None:
            self.query_params = {"token": "test-token"}
            self.closed_code: int | None = None

        async def close(self, code: int) -> None:
            self.closed_code = code

    async def fail_authenticate_websocket_user(*args: object, **kwargs: object) -> object:
        raise SQLAlchemyError("db down")

    monkeypatch.setattr(
        websocket_route,
        "authenticate_websocket_user",
        fail_authenticate_websocket_user,
    )

    socket = FakeWebSocket()

    await websocket_route.conversation_websocket(
        cast(WebSocket, socket),
        uuid.uuid4(),
    )

    assert socket.closed_code == 1011
