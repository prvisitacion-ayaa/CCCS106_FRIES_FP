
"""Health-check endpoint for the Learn2Earn API."""

from fastapi import APIRouter

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Confirm that the API server is running."""
    return {
        "status": "ok",
        "application": "Learn2Earn API",
    }