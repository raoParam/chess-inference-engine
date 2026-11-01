"""Configuration module for the Chess Inference Engine backend.

Layer: Global Configuration / Cross-cutting
Responsibility: Centralized definitions for engine settings, paths, evaluation thresholds,
and tuning constants optimized for high responsiveness on cloud free tiers.
"""

import logging
import os
from typing import Dict, List

logger = logging.getLogger(__name__)


def _load_env_file() -> None:
    """Loads environment variables from local .env files if present."""
    base_dir = os.path.dirname(__file__)
    for env_path in [
        os.path.join(base_dir, ".env"),
        os.path.join(base_dir, "..", ".env"),
    ]:
        if os.path.isfile(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            k = k.strip()
                            v = v.strip().strip("'\"")
                            if k and k not in os.environ:
                                os.environ[k] = v
            except Exception as exc:
                logger.warning("Failed to parse env file '%s': %s", env_path, exc)


_load_env_file()

# Initialize structured logging
from backend.logging_config import setup_logging

setup_logging()

# Stockfish Engine Executable Path (supports environment variable overrides)
STOCKFISH_PATH: str = os.getenv("STOCKFISH_PATH", "stockfish")

# Stockfish Hardware / Resource Constraints (Optimized for 512MB RAM & shared CPU)
STOCKFISH_THREADS: int = int(os.getenv("STOCKFISH_THREADS", "1"))
STOCKFISH_HASH_MB: int = int(os.getenv("STOCKFISH_HASH_MB", "16"))
STOCKFISH_ELO_CAP: int = int(os.getenv("STOCKFISH_ELO_CAP", "0"))   # 0 = uncapped

# Default / Single-Move Stockfish Analysis Parameters
STOCKFISH_DEPTH: int = int(os.getenv("STOCKFISH_DEPTH", "18"))
STOCKFISH_MULTIPV: int = int(os.getenv("STOCKFISH_MULTIPV", "2"))
DEFAULT_MOVE_TIME_LIMIT: float = float(os.getenv("DEFAULT_MOVE_TIME_LIMIT", "5.0"))

# Full-Game Position Screening Engine Parameters (Stage 1 Screening)
SCREENING_DEPTH: int = int(os.getenv("SCREENING_DEPTH", "18"))
SCREENING_MULTIPV: int = int(os.getenv("SCREENING_MULTIPV", "1"))
SCREENING_TIME_LIMIT: float = float(os.getenv("SCREENING_TIME_LIMIT", "0.5"))

# Selective Deep Analysis Engine Parameters (Stage 2 Critical Positions)
DEEP_ANALYSIS_DEPTH: int = int(os.getenv("DEEP_ANALYSIS_DEPTH", "16"))
DEEP_ANALYSIS_MULTIPV: int = int(os.getenv("DEEP_ANALYSIS_MULTIPV", "2"))
DEEP_ANALYSIS_TIME_LIMIT: float = float(os.getenv("DEEP_ANALYSIS_TIME_LIMIT", "2.5"))

# Move Evaluation Loss Thresholds (in Pawns)
EVAL_THRESHOLDS: Dict[str, float] = {
    "blunder": 2.0,
    "mistake": 0.9,
    "inaccuracy": 0.3,
}

# Sacrifice Compensation Threshold (in Pawns)
# If material is lost but eval_after > -SACRIFICE_COMPENSATION_THRESHOLD,
# consider it a compensated sacrifice rather than a blunder.
SACRIFICE_COMPENSATION_THRESHOLD: float = 0.5

# LLM API Settings
LLM_API_URL: str = os.getenv("LLM_API_URL", "https://api.anthropic.com/v1/messages")
EXPLAIN_MAX_PER_HOUR: int = int(os.getenv("EXPLAIN_MAX_PER_HOUR", "200"))
LICHESS_ENABLED: bool = os.getenv("LICHESS_ENABLED", "true").lower() in ("1", "true", "yes")

GEMINI_API_KEY_1: str = os.getenv("GEMINI_API_KEY_1", "").strip().strip('"').strip("'")
GEMINI_API_KEY_2: str = os.getenv("GEMINI_API_KEY_2", "").strip().strip('"').strip("'")
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'")
GROQ_MODELS: List[str] = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]

