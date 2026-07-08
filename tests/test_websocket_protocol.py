from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.models.message import Message
from app.websocket.protocol import error_event, message_event, parse_message_send


def test_parse_message_send_accepts_valid_payload() -> None:
    payload = parse_message_send({"type": "message.send", "content": "Hello"})

    assert payload.type == "message.send"
    assert payload.content == "Hello"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"type": "unknown", "content": "Hello"},
        {"type": "message.send"},
        {"type": "message.send", "content": ""},
    ],
)
def test_parse_message_send_rejects_invalid_payload(payload: object) -> None:
    with pytest.raises(ValueError):
        parse_message_send(payload)


def test_error_event_shape() -> None:
    assert error_event(code="invalid_payload", message="Invalid message payload.") == {
        "type": "error",
        "error": {
            "code": "invalid_payload",
            "message": "Invalid message payload.",
        },
    }


def test_message_event_shape() -> None:
    conversation_id = uuid4()
    message_id = uuid4()
    sender_id = uuid4()
    created_at = datetime.now(UTC)

    message = Message(
        id=message_id,
        conversation_id=conversation_id,
        sender_id=sender_id,
        role="user",
        content="Hello",
        created_at=created_at,
    )

    assert message_event(message) == {
        "type": "message.created",
        "conversation_id": str(conversation_id),
        "message_id": str(message_id),
        "role": "user",
        "content": "Hello",
        "created_at": created_at.isoformat(),
    }
