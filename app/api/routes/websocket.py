import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.db.session import AsyncSessionLocal
from app.services.messages import create_assistant_reply, create_user_message
from app.websocket.auth import (
    WebSocketAuthError,
    authenticate_websocket_user,
    ensure_conversation_access,
)
from app.websocket.manager import connection_manager
from app.websocket.protocol import error_event, message_event, parse_message_send
from app.websocket.pubsub import redis_broadcaster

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

    await connection_manager.connect(conversation_id, websocket)
    await websocket.send_json(
        {"type": "connection.accepted", "conversation_id": str(conversation_id)}
    )

    try:
        while True:
            try:
                payload = await websocket.receive_json()
                message_payload = parse_message_send(payload)
            except ValueError:
                await websocket.send_json(
                    error_event(code="invalid_payload", message="Invalid message payload")
                )
                continue

            async with AsyncSessionLocal() as session:
                user_message = await create_user_message(
                    session,
                    conversation_id=conversation_id,
                    sender_id=user.id,
                    content=message_payload.content,
                )
            await redis_broadcaster.publish(conversation_id, message_event(user_message))

            async with AsyncSessionLocal() as session:
                assistant_message = await create_assistant_reply(
                    session,
                    conversation_id=conversation_id,
                    user_content=message_payload.content,
                )

            await redis_broadcaster.publish(conversation_id, message_event(assistant_message))
    except WebSocketDisconnect:
        pass
    finally:
        connection_manager.disconnect(conversation_id, websocket)
