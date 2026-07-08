import asyncio
import json
import logging
import uuid
from contextlib import suppress
from dataclasses import dataclass
from typing import cast

import redis.asyncio as redis
from redis.asyncio.client import PubSub, Redis
from redis.exceptions import RedisError

from app.core.config import settings
from app.websocket.manager import ConnectionManager, connection_manager

CHANNEL_NAME = "chat:conversation-events"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RedisEvent:
    conversation_id: uuid.UUID
    payload: dict[str, object]


def encode_event(conversation_id: uuid.UUID, payload: dict[str, object]) -> str:
    return json.dumps({"conversation_id": str(conversation_id), "payload": payload})


def decode_event(raw: str | bytes) -> RedisEvent:
    if isinstance(raw, bytes):
        raw = raw.decode()

    raw_data: object = json.loads(raw)

    if not isinstance(raw_data, dict):
        raise ValueError("Redis event must be an object")

    data = cast(dict[str, object], raw_data)
    conversation_id = data.get("conversation_id")
    payload = data.get("payload")

    if not isinstance(conversation_id, str):
        raise ValueError("Redis event conversation_id must be a string")

    if not isinstance(payload, dict):
        raise ValueError("Redis event payload must be an object")

    return RedisEvent(
        conversation_id=uuid.UUID(conversation_id),
        payload=cast(dict[str, object], payload),
    )


class RedisBroadcaster:
    def __init__(self, redis_url: str, manager: ConnectionManager, instance_id: str) -> None:
        self._redis_url = redis_url
        self._manager = manager
        self._instance_id = instance_id
        self._client: Redis | None = None
        self._pubsub: PubSub | None = None
        self._listener_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._client = redis.from_url(self._redis_url, decode_responses=True)
        self._pubsub = self._client.pubsub()
        await self._pubsub.subscribe(CHANNEL_NAME)
        logger.info("redis broadcaster started instance_id=%s", self._instance_id)
        self._listener_task = asyncio.create_task(self._listen())

    async def stop(self) -> None:
        if self._listener_task is not None:
            self._listener_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._listener_task

        if self._pubsub is not None:
            await self._pubsub.unsubscribe(CHANNEL_NAME)
            await self._pubsub.aclose()  # type: ignore[no-untyped-call]

        if self._client is not None:
            await self._client.aclose()

    async def publish(self, conversation_id: uuid.UUID, payload: dict[str, object]) -> None:
        if self._client is None:
            raise RuntimeError("Redis broadcaster not started")

        logger.info(
            "publishing redis event instance_id=%s conversation_id=%s",
            self._instance_id,
            conversation_id,
        )
        await self._client.publish(CHANNEL_NAME, encode_event(conversation_id, payload))

    async def _listen(self) -> None:
        if self._pubsub is None:
            raise RuntimeError("Redis broadcaster not started")

        while True:
            try:
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )
            except asyncio.CancelledError:
                raise
            except RedisError:
                logger.exception("redis subscriber read failed instance_id=%s", self._instance_id)
                await asyncio.sleep(1)
                continue

            if not isinstance(message, dict):
                continue

            if message.get("type") != "message":
                continue

            message_data = message.get("data")
            if not isinstance(message_data, str | bytes):
                continue

            try:
                event = decode_event(message_data)
                logger.info(
                    "received redis event instance_id=%s conversation_id=%s",
                    self._instance_id,
                    event.conversation_id,
                )
            except ValueError:
                continue
            await self._manager.broadcast(event.conversation_id, event.payload)


redis_broadcaster = RedisBroadcaster(settings.redis_url, connection_manager, settings.instance_id)
