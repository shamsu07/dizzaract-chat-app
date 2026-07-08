import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message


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
