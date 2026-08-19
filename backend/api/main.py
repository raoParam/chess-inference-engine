"""Main application entrypoint for the Chess Inference Engine API.

Layer: API Layer
Responsibility: Configures FastAPI application instance, CORS middleware,
and mounts API routers for health checks and analysis endpoints.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.routes.health import router as health_router
from backend.api.routes.analyze import router as analyze_router

app = FastAPI(
    title="Chess Inference Engine API",
    description="Backend service providing human-readable chess move reasoning and coaching insights.",
    version="2.0.0",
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
