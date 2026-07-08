import uuid
from collections import defaultdict

from fastapi import WebSocket, status


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)

    async def connect(self, conversation_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[conversation_id].add(websocket)

    def disconnect(self, conversation_id: uuid.UUID, websocket: WebSocket) -> None:
        sockets = self._connections.get(conversation_id)
        if sockets is None:
            return
        sockets.discard(websocket)

        if not sockets:
            self._connections.pop(conversation_id, None)

    async def broadcast(self, conversation_id: uuid.UUID, payload: dict[str, object]) -> None:
        sockets = list(self._connections.get(conversation_id, set()))

        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except RuntimeError:
                self.disconnect(conversation_id, websocket)

    async def close_all(self) -> None:
        conversations = list(self._connections.items())

        for conversation_id, sockets in conversations:
            for websocket in list(sockets):
                try:
                    await websocket.close(code=status.WS_1012_SERVICE_RESTART)
                except RuntimeError:
                    pass
                finally:
                    self.disconnect(conversation_id, websocket)


connection_manager = ConnectionManager()
