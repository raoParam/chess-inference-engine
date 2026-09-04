"""Move Classifier Engine.

Layer: Layer 3 — Classification
Responsibility: Combines engine evaluation shifts, position facts (PositionDelta),
and inferred chess concepts (ConceptMatch) into authoritative move classifications
(BRILLIANT, GREAT, BEST, GOOD, INACCURACY, MISTAKE, BLUNDER) and insightful summary reasons.
"""

from typing import List, Optional, Tuple

import chess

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
    is_best_move = (
        stockfish_before.best_move == delta.move_san
        or stockfish_before.best_move == delta.move_uci
    )

    # 1. Mate checks
    if stockfish_after.mate_in == 0:
        return "BEST", "Checkmate delivered."

    mover_has_mate = (
        (delta.color == "white" and stockfish_after.mate_in is not None and stockfish_after.mate_in > 0)
        or (delta.color == "black" and stockfish_after.mate_in is not None and stockfish_after.mate_in < 0)
    )
    mover_blundered_mate = (
        (delta.color == "white" and stockfish_after.mate_in is not None and stockfish_after.mate_in < 0)
        or (delta.color == "black" and stockfish_after.mate_in is not None and stockfish_after.mate_in > 0)
    )

    if mover_has_mate:
        return "BEST", "Forced checkmate sequence found."
    if mover_blundered_mate and not is_best_move:
        return "BLUNDER", "Blunders into a forced checkmate sequence."
    if is_best_move and mover_blundered_mate:
        return "BEST", "Best defensive try in a critical position."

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

    # 4. Top Engine Choice / Tactical Excellence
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

    # 5. Compensated Sacrifice Check
    is_compensated_sacrifice = (
        delta.material_delta < 0
        and stockfish_after.eval > -SACRIFICE_COMPENSATION_THRESHOLD
    )

    # 6. Negative thresholds for non-best moves: BLUNDER, MISTAKE, INACCURACY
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

    return "GOOD", "Solid move maintaining evaluation."


def get_best_move_explanation(
    best_move: str,
    concepts_on_best: Optional[List[ConceptMatch]] = None,
    fen_before: Optional[str] = None,
) -> str:
    """Generates an insightful, contextual explanation of why the recommended best move is superior.

    Inputs:
        best_move: SAN or UCI of the engine's best move.
        concepts_on_best: Optional list of ConceptMatch objects found for the best move.
        fen_before: Optional FEN string of the position before the move.

    Outputs:
        str: Contextual and actionable explanatory sentence.
    """
    if concepts_on_best:
        top_concept = concepts_on_best[0]
        cid = top_concept.concept_id

        concept_reasons = {
            "hanging_piece": "It avoids leaving a piece undefended and secures your material.",
            "fork": "It creates a multi-target fork against two or more enemy pieces simultaneously.",
            "pin": "It establishes a tactical pin, restricting enemy counterplay along the line.",
            "discovered_attack": "It creates a dangerous discovered attack with uncovered battery pressure.",
            "material_gain": "It captures material safely and converts the advantage.",
            "removal_of_defender": "It eliminates a key enemy defender safeguarding the target square.",
            "develops_piece": "It activates your piece toward dynamic central squares.",
            "develops_with_tempo": "It mobilizes a piece with tempo while attacking an exposed opponent piece.",
            "connecting_rooks": "It completes castling, secures the king, and coordinates the rooks.",
            "premature_queen_movement": "It develops minor pieces first before committing heavy pieces.",
            "repeated_piece_movement": "It mobilizes fresh pieces instead of making redundant moves.",
        }

        if cid in concept_reasons:
            return concept_reasons[cid]

    if not best_move or best_move == "?":
        return "Maintains optimal piece coordination and central stability."

    # Dynamic heuristic inspection of the best move SAN/UCI string
    clean_move = best_move.strip()

    # 1. Castling
    if clean_move in ("O-O", "O-O-O", "0-0", "0-0-0"):
        return "Secures the king behind a protective pawn shelter and connects the back-rank rooks."

    # 2. Checks delivered
    if clean_move.endswith("+") or clean_move.endswith("#"):
        return "Delivers a forcing check to disrupt the opponent's coordination and seize the initiative."

    # 3. Captures
    if "x" in clean_move:
        return f"Captures on {clean_move.split('x')[-1].rstrip('+#')} to maintain or increase material advantage."

    # 4. Central pawn advances
    if clean_move in ("e4", "e5", "d4", "d5", "c4", "c5"):
        return f"Plays {clean_move} to stake a direct claim in the center and free diagonal lines for bishop and queen."

    # 5. Knights
    if clean_move.startswith("N"):
        dest = clean_move[1:].lstrip("abcdefgh12345678").rstrip("+#")
        return f"Develops the knight toward {dest or 'the center'}, controlling key outpost squares and challenging the enemy."

    # 6. Bishops
    if clean_move.startswith("B"):
        dest = clean_move[1:].lstrip("abcdefgh12345678").rstrip("+#")
        return f"Positions the bishop actively on {dest or 'an open diagonal'}, controlling long range sightlines."

    # 7. Rooks
    if clean_move.startswith("R"):
        return f"Places the rook actively to contest the open file and exert pressure on the enemy camp."

    # 8. Queen
    if clean_move.startswith("Q"):
        return f"Relocates the queen to an active yet safe square, coordinating with friendly pieces."

    # 9. King
    if clean_move.startswith("K"):
        return "Improves king placement and steps away from potential tactical pins and checks."

    # 10. General pawn push
    if len(clean_move) == 2 or (len(clean_move) > 2 and clean_move[0].islower()):
        return f"Advances the pawn to {clean_move} to gain space and strengthen the pawn structure."

    return "Improves piece harmony, maintains material safety, and controls vital squares."
