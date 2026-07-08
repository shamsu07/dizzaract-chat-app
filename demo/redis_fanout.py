import asyncio
import json
from uuid import uuid4

import httpx
import websockets

API_1 = "http://localhost:8000"
WS_1 = "ws://localhost:8000"
WS_2 = "ws://localhost:8001"
PASSWORD = "some-long-big-password"


async def signup(client: httpx.AsyncClient) -> str:
    response = await client.post(
        f"{API_1}/auth/signup",
        json={
            "email": f"demo-{uuid4()}@test.com",
            "password": PASSWORD,
        },
    )
    response.raise_for_status()
    return str(response.json()["access_token"])


async def create_conversation(client: httpx.AsyncClient, token: str) -> str:
    response = await client.post(
        f"{API_1}/conversations",
        json={"title": "redis fanout"},
        headers={"Authorization": f"Bearer {token}"},
    )
    response.raise_for_status()
    return str(response.json()["id"])


async def receive_message_events(socket: websockets.ClientConnection) -> list[dict[str, object]]:
    events: list[dict[str, object]] = []

    while len(events) < 2:
        raw_event = await asyncio.wait_for(socket.recv(), timeout=10)
        event = json.loads(raw_event)
        print("api-2 received:", event)

        if event.get("type") == "message.created":
            events.append(event)

    return events


async def main() -> None:
    async with httpx.AsyncClient() as client:
        token = await signup(client)
        conversation_id = await create_conversation(client, token)

    api_1_socket_url = f"{WS_1}/ws/conversations/{conversation_id}?token={token}"
    api_2_socket_url = f"{WS_2}/ws/conversations/{conversation_id}?token={token}"

    async with (
        websockets.connect(api_1_socket_url) as api_1_socket,
        websockets.connect(api_2_socket_url) as api_2_socket,
    ):
        print("api-1 connected:", await api_1_socket.recv())
        print("api-2 connected:", await api_2_socket.recv())

        await api_1_socket.send(
            json.dumps(
                {
                    "type": "message.send",
                    "content": "Hello from api-1",
                }
            )
        )

        events = await receive_message_events(api_2_socket)

    roles = [event.get("role") for event in events]
    assert roles == ["user", "assistant"]

    print("SUCCESS: api-2 received user and assistant messages through redis fanout")


if __name__ == "__main__":
    asyncio.run(main())
