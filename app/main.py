from fastapi import FastAPI

app = FastAPI(
    title="Realtime AI Chat Backend",
    version="0.1.0"
)

@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "healthy"}