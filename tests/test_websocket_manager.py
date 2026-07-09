import uuid
from typing import Any, cast

from fastapi import WebSocket, status

from app.websocket.manager import ConnectionManager


class FakeWebSocket:
    def __init__(self) -> None:
        self.accepted = False
        self.sent_payloads: list[dict[str, object]] = []
        self.closed_code: int | None = None

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, payload: Any) -> None:
        self.sent_payloads.append(cast(dict[str, object], payload))

    async def close(self, code: int) -> None:
        self.closed_code = code


class FailingWebSocket(FakeWebSocket):
    async def send_json(self, payload: Any) -> None:
        raise RuntimeError("socket closed")


async def test_connection_manager_broadcasts_to_connected_sockets() -> None:
    manager = ConnectionManager()
    conversation_id = uuid.uuid4()
    first_socket = FakeWebSocket()
    second_socket = FakeWebSocket()

    await manager.connect(conversation_id, cast(WebSocket, first_socket))
    await manager.connect(conversation_id, cast(WebSocket, second_socket))

    payload: dict[str, object] = {"type": "message.created", "content": "Hello"}
    await manager.broadcast(conversation_id, payload)

    assert first_socket.accepted
    assert second_socket.accepted
    assert first_socket.sent_payloads == [payload]
    assert second_socket.sent_payloads == [payload]


async def test_connection_manager_removes_dead_socket_on_broadcast() -> None:
    manager = ConnectionManager()
    conversation_id = uuid.uuid4()
    failing_socket = FailingWebSocket()
    healthy_socket = FakeWebSocket()

    await manager.connect(conversation_id, cast(WebSocket, failing_socket))
    await manager.connect(conversation_id, cast(WebSocket, healthy_socket))

    payload: dict[str, object] = {"type": "message.created", "content": "Hello"}
    await manager.broadcast(conversation_id, payload)
    await manager.broadcast(conversation_id, payload)

    assert healthy_socket.sent_payloads == [payload, payload]


async def test_connection_manager_closes_all_sockets() -> None:
    manager = ConnectionManager()
    conversation_id = uuid.uuid4()
    socket = FakeWebSocket()

    await manager.connect(conversation_id, cast(WebSocket, socket))

    await manager.close_all()

    assert socket.closed_code == status.WS_1012_SERVICE_RESTART
