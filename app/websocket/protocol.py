from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.models.message import Message


class MessageSendPayload(BaseModel):
    type: Literal["message.send"]
    content: str = Field(min_length=1, max_length=4000)


def parse_message_send(payload: object) -> MessageSendPayload:
    try:
        return MessageSendPayload.model_validate(payload)
    except ValidationError as exc:
        raise ValueError("Invalid message payload") from exc


def error_event(*, code: str, message: str) -> dict[str, object]:
    return {"type": "error", "error": {"code": code, "message": message}}


def message_event(message: Message) -> dict[str, object]:
    return {
        "type": "message.created",
        "conversation_id": str(message.conversation_id),
        "message_id": str(message.id),
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at.isoformat(),
    }
