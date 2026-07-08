import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message


async def create_message(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    sender_id: uuid.UUID | None,
    role: str,
    content: str,
) -> Message:
    message = Message(
        conversation_id=conversation_id, sender_id=sender_id, role=role, content=content
    )
    session.add(message)
    await session.flush()
    await session.refresh(message)
    return message


async def list_messages_for_conversation(
    session: AsyncSession, *, conversation_id: uuid.UUID, limit: int, offset: int
) -> list[Message]:
    messages = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
        .limit(limit)
        .offset(offset)
    )
    return list(messages.scalars().all())
