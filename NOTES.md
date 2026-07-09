# Notes

Kept this small on purpose — the assignment is really about backend shape (auth, websockets, Redis fanout, persistence, lifecycle), so I skipped product features that didn't help prove those.

## Structure

- `app/api/routes` — HTTP + WS entry points
- `app/services` — signup/login, conversation ops, message creation
- `app/repositories` — SQLAlchemy queries, kept out of route handlers
- `app/models` — DB models
- `app/schemas` — Pydantic request/response models
- `app/websocket` — socket auth, connection manager, protocol helpers, Redis pub/sub
- `app/core` — config, security, logging

Routes are thin: parse request, call service, translate known errors into HTTP/WS responses. Actual flow lives in the service layer.

## Auth

HTTP: bearer access token. Signup/login return a short-lived JWT + refresh token. Passwords hashed with Argon2, refresh tokens stored as hashes.

WS auth is a query param:

```
/ws/conversations/{conversation_id}?token=<access_token>
```

Went with this because it works everywhere — scripts, browser, Postman — without custom headers. Downside: tokens in query params can leak into logs/proxies. Mitigated by redacting `token=` in logs and turning off Uvicorn access logs in Docker.

For a real frontend I'd probably switch to a first-message auth frame instead — socket sits open pre-auth for a moment, but no token in the URL. Subprotocol-based auth avoids the URL problem too but tends to trip up client libraries. Query param + redaction was the simplest tradeoff for this scope.

Missing/invalid/expired/unknown-user tokens all get rejected. WS auth failures close with `1008`. DB failure during WS auth closes with `1011` — didn't want to mislabel it as an auth failure.

## Message protocol

Client sends:
```json
{
  "type": "message.send",
  "content": "Hello"
}
```

Server emits persisted messages (same event for user + assistant, role differs):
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

Errors:
```json
{
  "type": "error",
  "error": {
    "code": "invalid_payload",
    "message": "Invalid message payload"
  }
}
```

No ack, no client-supplied message id, no sequence numbers, no typing/presence events. Useful in a real chat product, out of scope here.

## Redis fan-out

Each API instance only tracks its own local WS connections. On message create, it publishes to Redis. Every instance runs a Redis subscriber (started in the app lifespan) and rebroadcasts to whatever local sockets are on that conversation.

One channel for everything:
```
chat:conversation-events
```
instead of per-conversation channels — keeps subscriber lifecycle simple at this scale. Would reconsider sharding/filtering if conversation count got large.

Demo: two API containers, one client on `api-1`, another on `api-2`. A message sent through `api-1` shows up on `api-2`. That's the scaling behavior this is meant to prove.

## Persistence & history

Messages hit Postgres before broadcast. History is plain REST:
```
GET /conversations/{conversation_id}/messages?limit=50&offset=0
```

Offset pagination — fine at this size, easy to verify. Cursor pagination is the right answer at real scale, treated as out of scope here.

On reconnect the client just re-fetches history from Postgres. Demo also confirms history survives an API restart.

## Error handling

WS message-send handles these failure points separately: user message DB write, Redis publish, assistant reply generation, assistant DB write, assistant Redis publish. Recoverable ones return a structured socket error and keep the connection alive. Bad JSON payload → socket error, not a disconnect.

HTTP: unexpected SQLAlchemy errors are caught centrally and returned as `503`.

One deliberate gap: the user message is committed before the Redis publish. If publish fails after commit, the message is safely in history but live delivery for that event can be missed. Took that tradeoff because persistence beats live delivery. Real fix is an outbox table + retrying publisher — didn't build it here.

## Shutdown / lifecycle

Lifespan starts the Redis subscriber on boot. On shutdown it closes active sockets, stops the subscriber, closes Redis, disposes the SQLAlchemy engine. Connection manager removes sockets on disconnect and also prunes dead ones on a failed send.

## Secrets

Repo ships a local-only JWT secret so `docker compose up` works out of the box. It's rejected outside `ENVIRONMENT=local` — real envs need `JWT_SECRET_KEY` injected.Postgres credentials and Redis connection settings in compose are dev only.

## Cut from scope

Soft delete/restore, cursor pagination, typing indicators, presence, streamed assistant chunks, Redis rate limiting, client-id delivery guarantees, at-least-once redelivery on reconnect, metrics, OAuth, load testing numbers. All good features — didn't want to half-build them at the core's expense.

## If I had more time

- Outbox table for reliable publish-after-commit
- Isolated test DB — biggest gap right now, tests cover the risky paths (auth, persistence, WS routes, broadcast, error boundaries) but assume a running, migrated Postgres
- Cursor pagination for history
- Heartbeat/idle timeout for long-lived sockets
- Structured JSON logs for a real deployment