import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import AsyncSessionLocal
from app.services.messages import create_assistant_reply, create_user_message
from app.websocket.auth import (
    WebSocketAuthError,
    authenticate_websocket_user,
    ensure_conversation_access,
)
from app.websocket.manager import connection_manager
from app.websocket.protocol import (
    MessageSendPayload,
    error_event,
    message_event,
    parse_message_send,
)
from app.websocket.pubsub import redis_broadcaster

logger = logging.getLogger(__name__)
router = APIRouter(tags=["websocket"])


@router.websocket("/ws/conversations/{conversation_id}")
async def conversation_websocket(websocket: WebSocket, conversation_id: uuid.UUID) -> None:
    token = websocket.query_params.get("token")

    async with AsyncSessionLocal() as session:
        try:
            user = await authenticate_websocket_user(session, token=token)
            await ensure_conversation_access(
                session, user_id=user.id, conversation_id=conversation_id
            )
        except WebSocketAuthError:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        except SQLAlchemyError:
            logger.exception("database error while authenticating websocket")
            await websocket.close(code=status.WS_1011_INTERNAL_ERROR)
            return

    await connection_manager.connect(conversation_id, websocket)
    await websocket.send_json(
        {"type": "connection.accepted", "conversation_id": str(conversation_id)}
    )

    try:
        while True:
            message_payload = await _receive_message_payload(websocket)
            if message_payload is None:
                continue

            await _handle_message_send(
                websocket,
                conversation_id=conversation_id,
                user_id=user.id,
                message_payload=message_payload,
            )
    except WebSocketDisconnect:
        pass
    finally:
        connection_manager.disconnect(conversation_id, websocket)


async def _receive_message_payload(websocket: WebSocket) -> MessageSendPayload | None:
    try:
        payload = await websocket.receive_json()
        return parse_message_send(payload)
    except ValueError:
        await _send_socket_error(
            websocket,
            code="invalid_payload",
            message="Invalid message payload",
        )
        return None


async def _handle_message_send(
    websocket: WebSocket,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    message_payload: MessageSendPayload,
) -> None:
    try:
        async with AsyncSessionLocal() as session:
            user_message = await create_user_message(
                session,
                conversation_id=conversation_id,
                sender_id=user_id,
                content=message_payload.content,
            )
    except SQLAlchemyError:
        logger.exception("database error while saving user message")
        await _send_socket_error(
            websocket,
            code="database_error",
            message="Message could not be processed.",
        )
        return

    try:
        await redis_broadcaster.publish(conversation_id, message_event(user_message))
    except (RedisError, RuntimeError):
        logger.exception("redis error while publishing user message")
        await _send_socket_error(
            websocket,
            code="broadcast_error",
            message="Message could not be broadcast.",
        )
        return

    try:
        async with AsyncSessionLocal() as session:
            assistant_message = await create_assistant_reply(
                session,
                conversation_id=conversation_id,
                user_content=message_payload.content,
            )
    except SQLAlchemyError:
        logger.exception("database error while saving assistant reply")
        await _send_socket_error(
            websocket,
            code="database_error",
            message="Assistant reply could not be saved.",
        )
        return
    except Exception:
        logger.exception("assistant error while generating reply")
        await _send_socket_error(
            websocket,
            code="assistant_error",
            message="Assistant reply could not be generated.",
        )
        return

    try:
        await redis_broadcaster.publish(conversation_id, message_event(assistant_message))
    except (RedisError, RuntimeError):
        logger.exception("redis error while publishing assistant message")
        await _send_socket_error(
            websocket,
            code="broadcast_error",
            message="Assistant reply could not be broadcast.",
        )


async def _send_socket_error(websocket: WebSocket, *, code: str, message: str) -> None:
    try:
        await websocket.send_json(error_event(code=code, message=message))
    except RuntimeError:
        pass
