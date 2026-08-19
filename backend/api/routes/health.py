"""Health check endpoint for the Chess Inference Engine API.

Layer: API Layer
Responsibility: Provides operational health status and verifies availability of external dependencies (e.g. Stockfish binary).
"""

import os
from fastapi import APIRouter
from pydantic import BaseModel
from backend.config import STOCKFISH_PATH

router = APIRouter()


class HealthResponse(BaseModel):
    """Response model for health check endpoint."""
    status: str
    stockfish_available: bool


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Checks service operational status and Stockfish executable availability.

    Inputs: None
    Outputs: HealthResponse with status and stockfish_available boolean flag.
    Does NOT: Run heavy engine evaluation or validate chess positions.
    """
    stockfish_available = os.path.isfile(STOCKFISH_PATH)
    return HealthResponse(
        status="ok",
        stockfish_available=stockfish_available,
    )
