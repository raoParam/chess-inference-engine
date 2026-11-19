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

# Mate Evaluation Maximum Baseline
MATE_EVAL_MAX: float = 999.0

# Move Evaluation Loss Thresholds (in Pawns)
EVAL_THRESHOLDS: Dict[str, float] = {
    "blunder": 2.0,
    "mistake": 0.9,
    "inaccuracy": 0.3,
}

# Sacrifice Compensation Threshold (in Pawns)
SACRIFICE_COMPENSATION_THRESHOLD: float = 0.5

# LLM API Settings & Rate Limits
LLM_API_URL: str = os.getenv("LLM_API_URL", "https://api.anthropic.com/v1/messages")
EXPLAIN_MAX_PER_HOUR: int = int(os.getenv("EXPLAIN_MAX_PER_HOUR", "200"))

GEMINI_API_KEY_1: str = os.getenv("GEMINI_API_KEY_1", "").strip().strip('"').strip("'")
GEMINI_API_KEY_2: str = os.getenv("GEMINI_API_KEY_2", "").strip().strip('"').strip("'")
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'")
GROQ_MODELS: List[str] = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]

# Chess.com PubAPI integration
CHESSCOM_USER_AGENT: str = os.getenv("CHESSLYSIS_USER_AGENT", "Chesslysis")
CHESSCOM_CONTACT: str = os.getenv("CHESSLYSIS_CONTACT", "")

