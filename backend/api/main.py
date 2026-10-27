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
from backend.config import GEMINI_API_KEY_1, GEMINI_API_KEY_2
from backend.explanation.llm_generator import call_gemini
from backend.api.routes.health import router as health_router
from backend.api.routes.analyze import router as analyze_router

logger = logging.getLogger(__name__)


def _mask(key: str) -> str:
    if not key:
        return "[NOT SET]"
    if len(key) <= 8:
        return "***"
    return f"{key[:4]}...{key[-4:]}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Server startup logging
    print("=" * 60)
    print(" Chess Inference Engine Backend Starting Up")
    print(f" [CONFIG] GEMINI_API_KEY_1 : {_mask(os.getenv('GEMINI_API_KEY_1', GEMINI_API_KEY_1))}")
    print(f" [CONFIG] GEMINI_API_KEY_2 : {_mask(os.getenv('GEMINI_API_KEY_2', GEMINI_API_KEY_2))}")
    print("=" * 60)

    try:
        keys = [
            ("GEMINI_API_KEY_1", os.getenv("GEMINI_API_KEY_1", GEMINI_API_KEY_1).strip().strip('"').strip("'")),
            ("GEMINI_API_KEY_2", os.getenv("GEMINI_API_KEY_2", GEMINI_API_KEY_2).strip().strip('"').strip("'")),
        ]
        for name, key in keys:
            if not key:
                logger.warning(f"{name}: NOT SET")
            else:
                length = len(key)
                first_3 = key[:3] if length >= 3 else key
                last_3 = key[-3:] if length >= 3 else key
                logger.info(f"{name}: length={length}, first_3='{first_3}', last_3='{last_3}'")
                res = call_gemini("Say hello in 5 words.", key)
                if res:
                    logger.info(f"{name} startup test: OK")
                else:
                    logger.warning(f"{name} startup test: FAILED")
    except Exception as exc:
        logger.error(f"Error during Gemini startup test: {exc}", exc_info=True)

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

