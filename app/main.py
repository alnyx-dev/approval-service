from fastapi import FastAPI

from app.middleware.auth import AuthMiddleware
from app.api.approval import router as approval_router

app = FastAPI(title="Approval Service", version="1.0.0")
app.add_middleware(AuthMiddleware)
app.include_router(approval_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}
