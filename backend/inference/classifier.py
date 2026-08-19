"""Move Classifier Engine.

Layer: Layer 3 — Classification
Responsibility: Combines engine evaluation shifts, position facts (PositionDelta),
and inferred chess concepts (ConceptMatch) into authoritative move classifications
(BRILLIANT, GREAT, BEST, GOOD, INACCURACY, MISTAKE, BLUNDER) and short summary reasons.
"""

from typing import List, Tuple

from backend.config import EVAL_THRESHOLDS, SACRIFICE_COMPENSATION_THRESHOLD
from backend.models import ConceptMatch, PositionDelta, StockfishResult


def classify_move(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult,
) -> Tuple[str, str]:
    """Classifies a move into BRILLIANT, GREAT, BEST, GOOD, INACCURACY, MISTAKE, or BLUNDER.

    Inputs:
        delta: PositionDelta observations.
        concepts: Matched chess concepts.
        stockfish_before: Stockfish evaluation before the move.
        stockfish_after: Stockfish evaluation after the move.

    Outputs:
        Tuple of (classification_label, short_reason).
    """
    # 1. Mate checks
    if stockfish_after.mate_in == 0:
        return "BEST", "Checkmate delivered."

    if stockfish_after.mate_in is not None and stockfish_after.mate_in > 0:
        return "BEST", "Forced checkmate sequence found."

    # 2. Evaluation delta from the mover's perspective
    raw_delta = stockfish_after.eval - stockfish_before.eval
    eval_delta = raw_delta if delta.color == "white" else -raw_delta

    # 3. Brilliant Move Check: Genuine piece sacrifice leading to winning advantage or mate
    if (
        delta.material_delta <= -100
        and eval_delta >= 0.8
        and stockfish_after.eval > 1.0
    ):
        return "BRILLIANT", "Extraordinary piece sacrifice creating a decisive tactical advantage."

    # 4. Compensated Sacrifice Check
    is_compensated_sacrifice = (
        delta.material_delta < 0
        and stockfish_after.eval > -SACRIFICE_COMPENSATION_THRESHOLD
    )

    # 5. Negative thresholds: BLUNDER, MISTAKE, INACCURACY
    if eval_delta <= -EVAL_THRESHOLDS["blunder"]:
        if is_compensated_sacrifice:
            return "GOOD", "Sound sacrifice with adequate compensation."
        return "BLUNDER", f"Severe evaluation drop of {eval_delta:.1f} pawns."

    if eval_delta <= -EVAL_THRESHOLDS["mistake"]:
        if is_compensated_sacrifice:
            return "GOOD", "Tactical piece play with compensation."
        return "MISTAKE", f"Noticeable evaluation drop of {eval_delta:.1f} pawns."

    if eval_delta <= -EVAL_THRESHOLDS["inaccuracy"]:
        return "INACCURACY", f"Inaccuracy leading to {eval_delta:.1f} pawns loss."

    # 6. Top Engine Choice: BEST
    is_best_move = (
        stockfish_before.best_move == delta.move_san
        or stockfish_before.best_move == delta.move_uci
    )

    # 7. GREAT Move Check: Significant positional improvement without simple material capture
    has_strong_concept = any(
        c.concept_id in ("fork", "pin", "discovered_attack", "develops_with_tempo")
        and c.confidence in ("high", "medium")
        for c in concepts
    )

    if (
        (eval_delta >= 0.5 or is_best_move)
        and delta.material_delta <= 0
        and has_strong_concept
    ):
        return "GREAT", "Sharp tactical or strategic find improving your position."

    if is_best_move:
        return "BEST", "Matches the engine's top choice."

    return "GOOD", "Solid move maintaining evaluation."


def get_best_move_explanation(
    best_move: str,
    concepts_on_best: List[ConceptMatch],
) -> str:
    """Generates a concise one-sentence reason why the recommended best move is good.

    Inputs:
        best_move: SAN or UCI of the engine's best move.
        concepts_on_best: List of ConceptMatch objects found for the best move.

    Outputs:
        str: Concise explanatory sentence.
    """
    if not concepts_on_best:
        return "This was the engine's recommended move."

    top_concept = concepts_on_best[0]
    cid = top_concept.concept_id

    concept_reasons = {
        "hanging_piece": "It prevents leaving a piece hanging.",
        "fork": "It creates a tactical fork against multiple enemy pieces.",
        "pin": "It establishes an effective pin against an enemy piece.",
        "discovered_attack": "It creates a dangerous discovered attack.",
        "material_gain": "It captures material safely.",
        "removal_of_defender": "It eliminates a key enemy defender.",
        "develops_piece": "It develops a piece toward active squares.",
        "develops_with_tempo": "It develops with tempo against an exposed enemy piece.",
        "connecting_rooks": "It secures the king and coordinates the rooks.",
    }

    return concept_reasons.get(cid, "This was the engine's recommended move.")
