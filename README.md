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
