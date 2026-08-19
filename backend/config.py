"""Configuration module for the Chess Inference Engine backend.

Layer: Global Configuration / Cross-cutting
Responsibility: Centralized definitions for engine settings, paths, evaluation thresholds,
and tuning constants across all layers of the application.
"""

import os
from typing import Dict

# Stockfish Engine Executable Path (supports environment variable overrides)
STOCKFISH_PATH: str = os.getenv("STOCKFISH_PATH", "stockfish")

# Default / Single-Move Stockfish Analysis Parameters
STOCKFISH_DEPTH: int = 20
STOCKFISH_MULTIPV: int = 3

# Full-Game Position Screening Engine Parameters (Stage 1 Screening)
SCREENING_DEPTH: int = 15
SCREENING_MULTIPV: int = 1

# Selective Deep Analysis Engine Parameters (Stage 2 Critical Positions)
DEEP_ANALYSIS_DEPTH: int = 20
DEEP_ANALYSIS_MULTIPV: int = 3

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
