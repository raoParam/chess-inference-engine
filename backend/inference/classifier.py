"""Move Classifier Engine.

Layer: Layer 3 — Classification
Responsibility: Combines engine evaluation shifts, position facts (PositionDelta),
and inferred chess concepts (ConceptMatch) into authoritative move classifications
(BRILLIANT, GREAT, BEST, EXCELLENT, GOOD, BOOK, INACCURACY, MISS, MISTAKE, BLUNDER)
based on expected points (win probability).
"""

import math
from typing import List, Optional, Tuple

import chess

from backend.engine.stockfish_client import MATE_EVAL_MAX
from backend.explanation.refutation import sacrifice_points
from backend.models import ConceptMatch, MoveAnalysisSchema, PositionDelta, StockfishResult


def expected_points(pawns: float, mover_is_white: bool) -> float:
    """Expected points (win probability) from the mover's point of view.

    Mate scores (abs(pawns) >= MATE_EVAL_MAX - 100) return 1.0 or 0.0 for the mover.
    Non-mate scores return 1 / (1 + exp(-0.00368208 * cp)), where cp is clamped to [-1000, 1000]
    and evaluated from the mover's perspective.
    """
    if abs(pawns) >= MATE_EVAL_MAX - 100:
        if pawns > 0:
            return 1.0 if mover_is_white else 0.0
        else:
            return 0.0 if mover_is_white else 1.0

    sign = 1 if mover_is_white else -1
    cp = max(-1000.0, min(1000.0, pawns * 100.0 * sign))
    return 1.0 / (1.0 + math.exp(-0.00368208 * cp))


def classify_move(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult,
    fen_before: str = "",
) -> Tuple[str, str]:
    """Classifies a move into BRILLIANT, GREAT, BEST, EXCELLENT, GOOD, INACCURACY, MISTAKE, or BLUNDER.

    Inputs:
        delta: PositionDelta observations.
        concepts: Matched chess concepts.
        stockfish_before: Stockfish evaluation before the move.
        stockfish_after: Stockfish evaluation after the move.
        fen_before: FEN string before the move (used for sacrifice analysis).

    Outputs:
        Tuple of (classification_label, short_reason).
    """
    mover_is_white = (delta.color == "white")
    ep_before = expected_points(stockfish_before.eval, mover_is_white)
    ep_after = expected_points(stockfish_after.eval, mover_is_white)
    loss = max(0.0, ep_before - ep_after)

    is_best_move = (
        stockfish_before.best_move == delta.move_san
        or stockfish_before.best_move == delta.move_uci
    )

    # 1. BOOK: unchanged
    if delta.move_san == "BOOK" or stockfish_before.best_move == "BOOK":
        return "BOOK", "Move matches known opening theory."

    # 2. BRILLIANT: loss <= 0.02 and sacrifice_points >= 2 and EP(before) < 0.90 and EP(after) >= 0.45
    sac_pts = (
        sacrifice_points(fen_before, delta.move_uci, stockfish_after.pv)
        if fen_before
        else 0
    )
    if loss <= 0.02 and sac_pts >= 2 and ep_before < 0.90 and ep_after >= 0.45:
        return "BRILLIANT", "Extraordinary piece sacrifice creating a decisive tactical advantage."

    # 3. GREAT: (played == best or loss <= 0.005) and alt_evals and EP(best) - EP(second) >= 0.15
    if (is_best_move or loss <= 0.005) and bool(stockfish_before.alt_evals):
        ep_best = expected_points(stockfish_before.eval, mover_is_white)
        ep_second = expected_points(stockfish_before.alt_evals[0], mover_is_white)
        if (ep_best - ep_second) >= 0.15:
            return "GREAT", "The only move that maintains the advantage."

    # 4. BEST: played move == engine's first choice
    if is_best_move:
        return "BEST", "Matches the engine's top choice."

    # 5. EXCELLENT: loss < 0.02
    if loss < 0.02:
        return "EXCELLENT", "An excellent move, nearly matching the best continuation."

    # 6. GOOD: loss < 0.05
    if loss < 0.05:
        return "GOOD", "A solid move."

    # 7. INACCURACY: loss < 0.10
    if loss < 0.10:
        return "INACCURACY", f"A minor inaccuracy with {loss:.2f} expected points loss."

    # 8. MISTAKE: loss < 0.20
    if loss < 0.20:
        return "MISTAKE", f"A mistake with {loss:.2f} expected points loss."

    # 9. BLUNDER: loss >= 0.20
    return "BLUNDER", f"A serious error with {loss:.2f} expected points loss."


def apply_miss_labels(moves: List[MoveAnalysisSchema]) -> List[MoveAnalysisSchema]:
    """Game-level post-pass applying the MISS label.

    For each move i > 0: if opponent's previous move (i-1) had loss >= 0.10
    AND this move's label is INACCURACY or MISTAKE
    AND EP(after) >= 0.45 for the mover, set this move's label to MISS.
    """
    for i in range(1, len(moves)):
        prev = moves[i - 1]
        curr = moves[i]
        if prev.ep_loss >= 0.10 and curr.classification in ("INACCURACY", "MISTAKE"):
            mover_is_white = curr.position_delta.color == "white"
            ep_after = expected_points(curr.eval_after, mover_is_white)
            if ep_after >= 0.45:
                curr.classification = "MISS"
    return moves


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
