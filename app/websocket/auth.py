import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenError, get_access_token_subject
from app.models.user import User
from app.repositories.conversations import get_conversation_for_owner
from app.repositories.users import get_user_by_id


class WebSocketAuthError(Exception):
    """Raised when a WebSocket connection is not authorized"""


async def authenticate_websocket_user(session: AsyncSession, *, token: str | None) -> User:
    if not token:
        raise WebSocketAuthError

    try:
        user_id = uuid.UUID(get_access_token_subject(token))
    except (TokenError, ValueError):
        raise WebSocketAuthError from None

    user = await get_user_by_id(session, user_id)
    if user is None:
        raise WebSocketAuthError

    return user


async def ensure_conversation_access(
    session: AsyncSession, *, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    conversation = await get_conversation_for_owner(
        session, conversation_id=conversation_id, owner_id=user_id
    )
    if conversation is None:
        raise WebSocketAuthError
