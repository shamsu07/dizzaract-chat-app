import asyncio
import os

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


async def main() -> None:
    access_token = os.environ["ACCESS_TOKEN"]
    conversation_id = os.environ["CONVERSATION_ID"]

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{API_BASE_URL}/conversations/{conversation_id}/messages",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()

    messages = response.json()["items"]
    for message in messages:
        print(message)

    assert messages, "Expected message history to contain at least one message"
    print("SUCCESS: message history survived API restart")


if __name__ == "__main__":
    asyncio.run(main())
