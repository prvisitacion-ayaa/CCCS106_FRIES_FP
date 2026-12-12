
"""Learn2Earn FastAPI application."""

from fastapi import FastAPI

from app.routers.auth import router as auth_router
from app.routers.health import router as health_router
from app.routers.notes import router as notes_router
from app.routers.moderation import router as moderation_router

app = FastAPI(
    title="Learn2Earn API",
    description="Central backend for the Learn2Earn academic note-sharing platform.",
    version="1.0.0",
)

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(notes_router, prefix="/api/v1")
app.include_router(moderation_router, prefix="/api/v1")