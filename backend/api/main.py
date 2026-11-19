"""Main application entrypoint for the Chess Inference Engine API.

Layer: API Layer
Responsibility: Configures FastAPI application instance, CORS middleware,
and mounts API routers for health checks and analysis endpoints.
"""

import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.config import GEMINI_API_KEY_1, GEMINI_API_KEY_2, GROQ_API_KEY
from backend.api.routes.health import router as health_router
from backend.api.routes.analyze import router as analyze_router
from backend.api.routes.chesscom import router as chesscom_router

logger = logging.getLogger(__name__)


def _mask(key: str) -> str:
    if not key:
        return "NOT SET"
    if len(key) <= 8:
        return "***"
    return f"{key[:4]}...{key[-4:]}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Server startup logging
    print("=" * 60)
    print(" Chess Inference Engine Backend Starting Up")
    print(f" [CONFIG] GROQ_API_KEY       : {_mask(os.getenv('GROQ_API_KEY', GROQ_API_KEY))}")
    print(f" [CONFIG] GEMINI_API_KEY_1   : {_mask(os.getenv('GEMINI_API_KEY_1', GEMINI_API_KEY_1))}")
    print(f" [CONFIG] GEMINI_API_KEY_2   : {_mask(os.getenv('GEMINI_API_KEY_2', GEMINI_API_KEY_2))}")
    print("=" * 60)
    yield
    print(" Chess Inference Engine Backend Shutting Down")


app = FastAPI(
    title="Chess Inference Engine API",
    description="Backend service providing human-readable chess move reasoning and coaching insights.",
    version="2.0.0",
    lifespan=lifespan,
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount endpoint routers
app.include_router(health_router)
app.include_router(analyze_router)
app.include_router(chesscom_router)

