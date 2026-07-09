# Realtime AI Chat Backend

Small FastAPI backend for the Gamed assignment. It has email/password auth, JWT + refresh tokens, conversation CRUD, persisted messages, WebSocket chat, mocked assistant replies, and Redis fan-out across two API instances.

I kept the README mostly runnable. The reasoning and tradeoffs are in [`NOTES.md`](NOTES.md).

## Stack

- Python 3.12
- FastAPI + WebSockets
- PostgreSQL
- Redis pub/sub
- SQLAlchemy async ORM + asyncpg
- Alembic
- Pydantic v2
- Docker Compose
- pytest, Ruff, mypy

## Run it

Prereqs: Docker, Docker Compose, Python 3.12, and `uv`.

Start the normal stack:

```bash
docker compose up --build
```

Apply migrations from another terminal:

```bash
uv run alembic upgrade head
```

Check the API:

```bash
curl http://localhost:8000/health
```

Expected:

```json
{"status":"healthy"}
```

The app uses local Docker defaults. `JWT_SECRET_KEY` has a local-only fallback so the stack runs out of the box; non-local environments must inject their own value.

## Checks

```bash
./scripts/check.sh
```

That runs:

```bash
uv run pytest
uv run ruff check .
uv run mypy app tests
docker compose config --quiet
```

## Postman

There is a small REST collection at:

```text
demo/postman_collection.json
```

It covers health, signup, login, create conversation, fetch history, and refresh token.

Postman keeps WebSocket requests separate from normal HTTP collections, so I kept the socket part as a small guide:

```text
demo/postman_websocket.md
```

## REST shape

Signup:

```bash
curl -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"demo@example.com","password":"correct-horse-battery-staple"}'
```

Login:

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"demo@example.com","password":"correct-horse-battery-staple"}'
```

Create a conversation:

```bash
curl -X POST http://localhost:8000/conversations \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -d '{"title":"Demo chat"}'
```

Fetch history:

```bash
curl "http://localhost:8000/conversations/<CONVERSATION_ID>/messages?limit=50&offset=0" \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

The other conversation endpoints are:

```text
GET    /conversations
PATCH  /conversations/{conversation_id}
DELETE /conversations/{conversation_id}
```

## WebSocket protocol

Connect:

```text
ws://localhost:8000/ws/conversations/<CONVERSATION_ID>?token=<ACCESS_TOKEN>
```

Client sends:

```json
{
  "type": "message.send",
  "content": "Hello"
}
```

Server emits persisted messages:

```json
{
  "type": "message.created",
  "conversation_id": "...",
  "message_id": "...",
  "role": "user",
  "content": "Hello",
  "created_at": "..."
}
```

The assistant reply is another `message.created` event with `role: "assistant"`.

Errors look like:

```json
{
  "type": "error",
  "error": {
    "code": "invalid_payload",
    "message": "Invalid message payload"
  }
}
```

## Two-replica proof

Start the replica demo stack:

```bash
docker compose --profile replica-demo up --build
```

Apply migrations:

```bash
uv run alembic upgrade head
```

Both APIs should be healthy:

```bash
curl http://localhost:8000/health
curl http://localhost:8001/health
```

Run the demo:

```bash
uv run python demo/redis_fanout.py
```

It signs up a user, creates a conversation, opens one socket to `api-1` and one to `api-2`, sends through `api-1`, and checks that `api-2` receives the user message and assistant reply through Redis.

Expected output includes:

```text
api-1 connected: ...
api-2 connected: ...
api-2 received: ... 'role': 'user' ...
api-2 received: ... 'role': 'assistant' ...
api-2 disconnected
api-2 reconnected: ...
ACCESS_TOKEN: ...
CONVERSATION_ID: ...
SUCCESS: api-2 received user and assistant messages through redis fanout
SUCCESS: api-2 disconnected and reconnected
SUCCESS: message history contains both messages after reconnect
```

To check history after an API restart, keep the printed token and conversation id:

```bash
docker compose restart api-1 api-2
```

Then:

```bash
ACCESS_TOKEN='<printed access token>' \
CONVERSATION_ID='<printed conversation id>' \
uv run python demo/fetch_history.py
```

Expected:

```text
SUCCESS: message history survived API restart
```

Logs also show the two instances:

```bash
docker compose --profile replica-demo logs api-1 api-2
```

Look for:

```text
instance_id=api-1
instance_id=api-2
publishing redis event
received redis event
```

## Scope cuts

Skipped on purpose: typing indicators, presence, streamed assistant chunks, OAuth, metrics, delivery guarantees, soft delete/restore, cursor pagination, Redis rate limiting, and load-test numbers.

More detail is in [`NOTES.md`](NOTES.md).
