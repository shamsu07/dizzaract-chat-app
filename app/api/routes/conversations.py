import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies.auth import SessionDep, get_current_user
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreateRequest,
    ConversationResponse,
    ConversationUpdateRequest,
    MessageHistoryResponse,
    MessageResponse,
)
from app.services.conversations import (
    ConversationNotFoundError,
    create_user_conversation,
    delete_user_conversation,
    list_user_conversation_messages,
    list_user_conversations,
    rename_user_conversation,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])

CurrentUserDep = Annotated[User, Depends(get_current_user)]
LimitParam = Annotated[int, Query(ge=1, le=100)]
OffsetParam = Annotated[int, Query(ge=0)]


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreateRequest, current_user: CurrentUserDep, session: SessionDep
) -> ConversationResponse:
    conversation = await create_user_conversation(
        session, owner_id=current_user.id, title=payload.title
    )
    return ConversationResponse.model_validate(conversation)


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(
    current_user: CurrentUserDep, session: SessionDep
) -> list[ConversationResponse]:
    conversations = await list_user_conversations(session, owner_id=current_user.id)
    return [ConversationResponse.model_validate(conversation) for conversation in conversations]


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def rename_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdateRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ConversationResponse:
    try:
        conversation = await rename_user_conversation(
            session, owner_id=current_user.id, conversation_id=conversation_id, title=payload.title
        )
        return ConversationResponse.model_validate(conversation)
    except ConversationNotFoundError as exc:
        raise _not_found() from exc


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> None:
    try:
        await delete_user_conversation(
            session,
            owner_id=current_user.id,
            conversation_id=conversation_id,
        )
    except ConversationNotFoundError as exc:
        raise _not_found() from exc


@router.get("/{conversation_id}/messages", response_model=MessageHistoryResponse)
async def get_message_history(
    conversation_id: uuid.UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
    limit: LimitParam = 50,
    offset: OffsetParam = 0,
) -> MessageHistoryResponse:
    try:
        messages = await list_user_conversation_messages(
            session,
            owner_id=current_user.id,
            conversation_id=conversation_id,
            limit=limit,
            offset=offset,
        )
    except ConversationNotFoundError as exc:
        raise _not_found() from exc

    return MessageHistoryResponse(
        items=[MessageResponse.model_validate(message) for message in messages],
        limit=limit,
        offset=offset,
    )


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "conversation_not_found", "message": "Conversation not found"},
    )
