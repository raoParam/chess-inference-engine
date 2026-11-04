"""Health check endpoint for the Chess Inference Engine API."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    """Response model for health check endpoint."""
    status: str
    engine_mode: str = "client"


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Checks service operational status."""
    return HealthResponse(
        status="ok",
        engine_mode="client",
    )
