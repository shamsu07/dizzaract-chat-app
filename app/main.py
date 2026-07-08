from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.conversations import router as conversations_router
from app.api.routes.websocket import router as websocket_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import engine
from app.models.registry import load_models
from app.websocket.manager import connection_manager
from app.websocket.pubsub import redis_broadcaster

load_models()
configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await redis_broadcaster.start()
    try:
        yield
    finally:
        await connection_manager.close_all()
        await redis_broadcaster.stop()
        await engine.dispose()


app = FastAPI(
    title="Realtime AI Chat Backend",
    version="0.1.0",
    lifespan=lifespan,
)

cors_origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

app.include_router(auth_router)
app.include_router(conversations_router)
app.include_router(websocket_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "healthy"}
