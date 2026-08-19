"""Candidate move selection for Stage 2 selective deep engine analysis.

Layer: Layer 3 Helper / Inference
Responsibility: Inspects Stage 1 preliminary move analyses and deterministically identifies
critical candidate positions (blunders, mistakes, inaccuracies, evaluation swings, or tactical anomalies)
that require authoritative Stage 2 deep analysis (depth=20, multipv=3).
"""

from typing import List

from backend.config import EVAL_THRESHOLDS
from backend.models import MoveAnalysisSchema


def is_candidate_for_deep_analysis(move: MoveAnalysisSchema) -> bool:
    """Determines whether a single Stage 1 analyzed move warrants Stage 2 deep analysis.

    A move is selected if:
    1. It is classified as BLUNDER, MISTAKE, or INACCURACY.
    2. It experienced an evaluation drop meeting or exceeding the inaccuracy threshold (default: 0.30 pawns).
    3. It exhibits tactical volatility (e.g. critical tactical concepts matched such as hanging_piece or fork).
    """
    # 0. Book moves are theoretical continuations and do not need Stage 2 deep analysis
    if getattr(move, "opening_book_hit", False):
        return False

    # 1. Classification-based candidate filter
    if move.classification in ("BLUNDER", "MISTAKE", "INACCURACY"):
        return True

    # 2. Evaluation swing / centipawn loss threshold (conservative safety buffer)
    inaccuracy_threshold = EVAL_THRESHOLDS.get("inaccuracy", 0.3)
    if abs(move.eval_delta) >= inaccuracy_threshold:
        return True

    # 3. Critical concept triggers (e.g. high-confidence hanging pieces or tactical motifs)
    critical_tactical_concepts = {"hanging_piece", "fork", "pin", "removal_of_defender"}
    for concept in move.concepts_matched:
        if concept.concept_id in critical_tactical_concepts and concept.confidence == "high":
            return True

    return False


def select_deep_analysis_candidates(moves: List[MoveAnalysisSchema]) -> List[int]:
    """Inspects a list of Stage 1 move analyses and returns the 0-indexed indices of candidate moves."""
    candidate_indices: List[int] = []
    for idx, move in enumerate(moves):
        if is_candidate_for_deep_analysis(move):
            candidate_indices.append(idx)
    return candidate_indices
