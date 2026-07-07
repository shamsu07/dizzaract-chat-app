# Realtime AI Chat backend

Technical assignment backend built with Fast API, Python 3.12

## Local Smoke Run

```bash
uv sync
uv run uvicorn app.main:app --reload
curl http://localhost:8000/health
```