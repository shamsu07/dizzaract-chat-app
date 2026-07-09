# Postman WebSocket Demo

Postman keeps WebSocket requests separate from normal HTTP collections. So the JSON collection is only for the REST setup: health, signup, login, create conversation, history, and refresh token.

Start the two-replica stack:

```bash
docker compose --profile replica-demo up --build
uv run alembic upgrade head
```

Then in Postman:

1. Import `demo/postman_collection.json`.
2. Run `0. Health`, `1. Signup`, `2. Login`, and `3. Create Conversation`.
3. Copy these collection variables:
   - `access_token`
   - `conversation_id`
4. Open a new WebSocket request:

```text
ws://localhost:8000/ws/conversations/<conversation_id>?token=<access_token>
```

5. Open another WebSocket request:

```text
ws://localhost:8001/ws/conversations/<conversation_id>?token=<access_token>
```

6. Send this from the first socket:

```json
{
  "type": "message.send",
  "content": "Hello from Postman"
}
```

Both sockets should receive `message.created` events. One will be the user message and one will be the mocked assistant reply.

After that, run `4. Fetch History` in the collection. The same two messages should be returned from Postgres.

For the repeatable proof, use:

```bash
uv run python demo/redis_fanout.py
```
