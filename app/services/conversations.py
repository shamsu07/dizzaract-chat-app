import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.conversations import (
    create_conversation,
    delete_conversation,
    get_conversation_for_owner,
    list_conversations,
    update_conversation_title,
)
from app.repositories.messages import list_messages_for_conversation


class ConversationNotFoundError(Exception):
    """Raised when a conversation is not found"""


async def create_user_conversation(
    session: AsyncSession, *, owner_id: uuid.UUID, title: str
) -> Conversation:
    conversation = await create_conversation(session, owner_id=owner_id, title=title)
    await session.commit()
    return conversation


async def list_user_conversations(
    session: AsyncSession, *, owner_id: uuid.UUID
) -> list[Conversation]:
    return await list_conversations(session, owner_id=owner_id)


async def rename_user_conversation(
    session: AsyncSession, *, owner_id: uuid.UUID, conversation_id: uuid.UUID, title: str
) -> Conversation:
    conversation = await _get_owned_conversation(session, owner_id, conversation_id)
    updated_conversation = await update_conversation_title(
        session, conversation=conversation, title=title
    )
    await session.commit()
    return updated_conversation


async def delete_user_conversation(
    session: AsyncSession, *, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    conversation = await _get_owned_conversation(
        session, owner_id=owner_id, conversation_id=conversation_id
    )
    await delete_conversation(session, conversation)
    await session.commit()


async def list_user_conversation_messages(
    session: AsyncSession,
    *,
    owner_id: uuid.UUID,
    conversation_id: uuid.UUID,
    limit: int,
    offset: int,
) -> list[Message]:
    await _get_owned_conversation(session, owner_id, conversation_id)
    return await list_messages_for_conversation(
        session,
        conversation_id=conversation_id,
        limit=limit,
        offset=offset,
    )


async def _get_owned_conversation(
    session: AsyncSession, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation:
    conversation = await get_conversation_for_owner(
        session, conversation_id=conversation_id, owner_id=owner_id
    )
    if conversation is None:
        raise ConversationNotFoundError
    return conversation
