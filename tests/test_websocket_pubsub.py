import uuid

import pytest

from app.websocket.pubsub import decode_event, encode_event


def test_encode_and_decode_event() -> None:
    conversation_id = uuid.uuid4()
    payload: dict[str, object] = {
        "type": "message.created",
        "content": "Hello",
    }

    raw = encode_event(conversation_id, payload)
    event = decode_event(raw)

    assert event.conversation_id == conversation_id
    assert event.payload == payload


@pytest.mark.parametrize(
    "raw",
    [
        "{}",
        "[]",
        '{"conversation_id": 123, "payload": {}}',
        '{"conversation_id": "not-a-uuid", "payload": {}}',
        '{"conversation_id": "00000000-0000-0000-0000-000000000000", "payload": []}',
    ],
)
def test_decode_event_rejects_invalid_payload(raw: str) -> None:
    with pytest.raises((ValueError, TypeError)):
        decode_event(raw)
