import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.db.session import AsyncSessionLocal
from app.websocket.auth import (
    WebSocketAuthError,
    authenticate_websocket_user,
    ensure_conversation_access,
)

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

    await websocket.accept()
    await websocket.send_json(
        {"type": "connection.accepted", "conversation_id": str(conversation_id)}
    )

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        return
