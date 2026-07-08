from fastapi import FastAPI

from app.api.routes.auth import router as auth_router
from app.api.routes.conversations import router as conversations_router
from app.api.routes.websocket import router as websocket_router
from app.models.registry import load_models

load_models()

app = FastAPI(title="Realtime AI Chat Backend", version="0.1.0")

app.include_router(auth_router)
app.include_router(conversations_router)
app.include_router(websocket_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "healthy"}
