"""Configuration module for the Chess Inference Engine backend.

Layer: Global Configuration / Cross-cutting
Responsibility: Centralized definitions for engine settings, paths, evaluation thresholds,
and tuning constants optimized for high responsiveness on cloud free tiers.
"""

import os
from typing import Dict

# Stockfish Engine Executable Path (supports environment variable overrides)
STOCKFISH_PATH: str = os.getenv("STOCKFISH_PATH", "stockfish")

# Stockfish Hardware / Resource Constraints (Optimized for 512MB RAM & shared CPU)
STOCKFISH_THREADS: int = int(os.getenv("STOCKFISH_THREADS", "1"))
STOCKFISH_HASH_MB: int = int(os.getenv("STOCKFISH_HASH_MB", "64"))

# Default / Single-Move Stockfish Analysis Parameters
STOCKFISH_DEPTH: int = int(os.getenv("STOCKFISH_DEPTH", "30"))
STOCKFISH_MULTIPV: int = int(os.getenv("STOCKFISH_MULTIPV", "3"))
DEFAULT_MOVE_TIME_LIMIT: float = float(os.getenv("DEFAULT_MOVE_TIME_LIMIT", "15.0"))

# Full-Game Position Screening Engine Parameters (Stage 1 Screening)
SCREENING_DEPTH: int = int(os.getenv("SCREENING_DEPTH", "15"))
SCREENING_MULTIPV: int = int(os.getenv("SCREENING_MULTIPV", "1"))
SCREENING_TIME_LIMIT: float = float(os.getenv("SCREENING_TIME_LIMIT", "0.10"))

# Selective Deep Analysis Engine Parameters (Stage 2 Critical Positions)
DEEP_ANALYSIS_DEPTH: int = int(os.getenv("DEEP_ANALYSIS_DEPTH", "30"))
DEEP_ANALYSIS_MULTIPV: int = int(os.getenv("DEEP_ANALYSIS_MULTIPV", "3"))
DEEP_ANALYSIS_TIME_LIMIT: float = float(os.getenv("DEEP_ANALYSIS_TIME_LIMIT", "15.0"))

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
LLM_MAX_CALLS_PER_GAME: int = 3
LLM_ONLY_FOR_BLUNDERS: bool = True
