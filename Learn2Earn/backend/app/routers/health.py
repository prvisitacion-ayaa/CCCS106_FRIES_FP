"""Liveness and readiness endpoints for the Learn2Earn API."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text

from app.database import engine

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Confirm that the application process is responding."""
    return {"status": "ok", "application": "Learn2Earn API"}


@router.get("/health/ready")
def readiness_check() -> dict[str, str]:
    """Confirm that the configured database can accept a connection."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The API database is not ready.",
        ) from exc
    return {"status": "ready", "database": "connected"}
