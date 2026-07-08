# Realtime AI Chat backend

Technical assignment backend built with Fast API, Python 3.12

## Local Smoke Run

```bash
uv sync
uv run uvicorn app.main:app --reload
curl http://localhost:8000/health
```

## Database Migrations

Start Postgres and Redis:

```bash
docker compose up -d postgres redis
```

Run migrations:
```bash
uv run alembic upgrade head
```

## Quality Checks

```bash
./scripts/check.sh
```

## Prerequisites

- Python 3.12
- uv
- Docker, Docker Compose

## Environment

Local defaults are defined in `app/core/config.py`.

Docker Compose sets:

- `DATABASE_URL`
- `REDIS_URL`
- `JWT_SECRET_KEY`
- `JWT_ALGORITHM`
- `ACCESS_TOKEN_TTL_MINUTES`
- `REFRESH_TOKEN_TTL_DAYS`
- `INSTANCE_ID`

No real AI API key is required. The assistant response is mocked.

## Run With Docker Compose

Start the baseline stack:

```bash
docker compose up --build
```
The API is available at:

http://localhost:8000

Health check:
```bash
curl http://localhost:8000/health
```


## Quality Checks
```bash
./scripts/check.sh
```

This runs:
```bash
uv run pytest
uv run ruff check .
uv run mypy app tests
docker compose config
```

## API Flow
Sign up:
```bash
curl -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"demo@example.com","password":"correct-horse-battery-staple"}'
  ```

Create a conversation using the returned access token:
```bash
curl -X POST http://localhost:8000/conversations \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -d '{"title":"Demo chat"}'
```

Fetch message history:
```bash
curl http://localhost:8000/conversations/<CONVERSATION_ID>/messages \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

WebSocket Protocol
Connect:
```bash
ws://localhost:8000/ws/conversations/<CONVERSATION_ID>?token=<ACCESS_TOKEN>
```

Client sends:
```bash
{
  "type": "message.send",
  "content": "Hello"
}
Server emits:
{
  "type": "message.created",
  "conversation_id": "...",
  "message_id": "...",
  "role": "user",
  "content": "Hello",
  "created_at": "..."
}
The mock assistant emits another message.created event with:
{
  "role": "assistant"
}
Invalid payloads return:
{
  "type": "error",
  "error": {
    "code": "invalid_payload",
    "message": "Invalid message payload"
  }
}
```
## Two-Replica Redis Fan-Out Proof
Start two API replicas:
```bash
docker compose --profile replica-demo up --build
```

In another terminal, apply migrations:
```bash
uv run alembic upgrade head
```

Verify both replicas are healthy:
```bash
curl http://localhost:8000/health
curl http://localhost:8001/health
```

Run the proof script:
```bash
uv run python demo/redis_fanout.py
```

Expected output includes:
```bash
api-1 connected: ...
api-2 connected: ...
api-2 received: ... 'role': 'user' ...
api-2 received: ... 'role': 'assistant' ...
SUCCESS: api-2 received user and assistant messages through redis fanout
```

This proves:
- client A connected to replica 1 on port 8000
- client B connected to replica 2 on port 8001
- client A sent a message through replica 1
- replica 2 received the user message through Redis
- replica 2 received the assistant reply through Redis

Inspect logs:
```bash
docker compose --profile replica-demo logs api-1 api-2
```
Look for:
```bash
instance_id=api-1
instance_id=api-2
publishing redis event
received redis event
```
## Intentional Scope Cuts
The baseline does not implement:
- typing indicators
- presence events
- streamed assistant tokens
- OAuth login
- delivery guarantees with client-supplied message IDs
- load testing numbers