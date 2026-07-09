import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message
from app.repositories.messages import create_message
from app.services.assistant import generate_mock_assistant_reply


async def create_user_message(
    session: AsyncSession, *, conversation_id: uuid.UUID, sender_id: uuid.UUID, content: str
) -> Message:
    message = await create_message(
        session, conversation_id=conversation_id, sender_id=sender_id, role="user", content=content
    )
    await session.commit()
    return message


async def create_assistant_reply(
    session: AsyncSession, *, conversation_id: uuid.UUID, user_content: str
) -> Message:
    reply_content = generate_mock_assistant_reply(user_content)
    message = await create_message(
        session,
        conversation_id=conversation_id,
        sender_id=None,
        role="assistant",
        content=reply_content,
    )
    await session.commit()
    return message
