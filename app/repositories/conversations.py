import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation


async def create_conversation(
    session: AsyncSession, *, owner_id: uuid.UUID, title: str
) -> Conversation:
    conversation = Conversation(owner_id=owner_id, title=title)
    session.add(conversation)
    await session.flush()
    await session.refresh(conversation)
    return conversation


async def list_conversations(session: AsyncSession, *, owner_id: uuid.UUID) -> list[Conversation]:
    conversations = await session.execute(
        select(Conversation)
        .where(Conversation.owner_id == owner_id)
        .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
    )
    return list(conversations.scalars().all())


async def get_conversation_for_owner(
    session: AsyncSession, *, conversation_id: uuid.UUID, owner_id: uuid.UUID
) -> Conversation | None:
    conversation = await session.execute(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.owner_id == owner_id
        )
    )
    return conversation.scalar_one_or_none()


async def update_conversation_title(
    session: AsyncSession, *, conversation: Conversation, title: str
) -> Conversation:
    conversation.title = title
    await session.flush()
    await session.refresh(conversation)
    return conversation


async def delete_conversation(session: AsyncSession, conversation: Conversation) -> None:
    await session.delete(conversation)
    await session.flush()
