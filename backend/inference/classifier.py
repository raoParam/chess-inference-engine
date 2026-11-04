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

from backend.config import MATE_EVAL_MAX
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
    player_level: str = "intermediate",
    is_recapture: bool = False,
    **kwargs,
) -> Tuple[str, str]:
    """Classifies a move into BRILLIANT, GREAT, BEST, EXCELLENT, GOOD, BOOK, INACCURACY, MISTAKE, or BLUNDER.

    Inputs:
        delta: PositionDelta observations.
        concepts: Matched chess concepts.
        stockfish_before: Stockfish evaluation before the move.
        stockfish_after: Stockfish evaluation after the move.
        fen_before: FEN string before the move (used for sacrifice analysis).
        player_level: Coaching skill level (beginner, intermediate, advanced).
        is_recapture: Whether this move is a plain recapture.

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
        or loss <= 0.001
    )

    # 1. BOOK: unchanged
    if delta.move_san == "BOOK" or stockfish_before.best_move == "BOOK":
        return "BOOK", "Move matches known opening theory."

    # Check recapture and legal moves count
    if not is_recapture:
        is_recapture = getattr(delta, "is_recapture", False) or kwargs.get("is_recapture", False)

    legal_moves_count = kwargs.get("legal_moves_count")
    if legal_moves_count is None:
        if fen_before:
            try:
                b = chess.Board(fen_before)
                legal_moves_count = b.legal_moves.count()
            except Exception:
                legal_moves_count = 2
        else:
            legal_moves_count = 2

    # 2. BRILLIANT:
    # - loss <= 0.02 (best or near-best)
    # - a real sacrifice: net material given up >= 3 points (piece or exchange); use >= 2 pawns only when playerLevel is beginner
    #   or piece offered en prise with insufficient defenders
    # - not a plain recapture
    # - mover EP after the move >= 0.45 (not in a bad position)
    # - mover EP of the best line BEFORE the move < 0.90 (not already completely winning)
    sac_pts = (
        sacrifice_points(fen_before, delta.move_uci, stockfish_after.pv)
        if fen_before
        else getattr(delta, "sacrifice_points", kwargs.get("sacrifice_points", 0))
    )
    is_beginner = str(player_level).lower() == "beginner"

    # Direct piece sacrifice (piece offered on an attacked square with insufficient defenders)
    is_piece_offered = False
    piece_vals = {"pawn": 1, "knight": 3, "bishop": 3, "rook": 5, "queen": 9}
    p_val = piece_vals.get(delta.piece_moved, 0)
    cap_val = piece_vals.get(delta.captured_piece or "", 0)
    net_val = p_val - cap_val

    if delta.moved_piece_attacked and net_val >= 2 and delta.piece_moved in ("knight", "bishop", "rook", "queen"):
        if delta.moved_piece_defender_count_after == 0:
            is_piece_offered = True
        elif delta.moved_piece_attacker_value is not None and delta.moved_piece_attacker_value <= p_val:
            is_piece_offered = True

    is_exchange_sac = (
        delta.piece_moved == "rook"
        and (delta.captured_piece in ("knight", "bishop") or sac_pts >= 2 or is_piece_offered)
    )
    is_real_sacrifice = (
        (sac_pts >= 3)
        or is_exchange_sac
        or is_piece_offered
        or (sac_pts >= 2 and (is_beginner or delta.piece_moved in ("knight", "bishop", "rook", "queen")))
    )

    if (
        (is_best_move or loss <= 0.025)
        and is_real_sacrifice
        and not is_recapture
        and ep_after >= 0.45
        and ep_before < 0.90
    ):
        return "BRILLIANT", "Extraordinary piece sacrifice creating a decisive tactical advantage."

    # 3. GREAT:
    # - is_best_move or loss <= 0.025
    # - only-move: gap between best and 2nd-best alt_evals EP >= 0.15
    # - mover EP before < 0.95 (not already trivially winning)
    # - more than one legal move exists, and it is not a simple recapture
    if (
        (is_best_move or loss <= 0.025)
        and not is_recapture
        and legal_moves_count > 1
        and ep_before < 0.95
        and bool(stockfish_before.alt_evals)
    ):
        ep_best = expected_points(stockfish_before.eval, mover_is_white)
        ep_second = expected_points(stockfish_before.alt_evals[0], mover_is_white)
        if (ep_best - ep_second) >= 0.15:
            return "GREAT", "The only move that maintains the advantage."

    # 4. BEST: engine top move (or loss <= 0.001)
    if is_best_move:
        return "BEST", "Matches the engine's top choice."

    # 5. EXCELLENT: loss <= 0.02
    if loss <= 0.02:
        return "EXCELLENT", "An excellent move, nearly matching the best continuation."

    # 6. GOOD: loss <= 0.05
    if loss <= 0.05:
        return "GOOD", "A solid move."

    # 7. INACCURACY: loss <= 0.10
    if loss <= 0.10:
        return "INACCURACY", f"A minor inaccuracy with {loss:.2f} expected points loss."

    # 8. MISTAKE: loss <= 0.20
    if loss <= 0.20:
        return "MISTAKE", f"A mistake with {loss:.2f} expected points loss."

    # 9. BLUNDER: loss > 0.20
    return "BLUNDER", f"A serious error with {loss:.2f} expected points loss."


def apply_miss_labels(moves: List[MoveAnalysisSchema]) -> List[MoveAnalysisSchema]:
    """Game-level post-pass applying the MISS label.

    For each move i > 0:
    1. Standard miss: opponent's previous move lost >= 0.10 EP,
       this move is INACCURACY or MISTAKE, and mover EP after >= 0.45.
    2. Forced mate miss: if previous opponent move allowed a forced mate for the mover
       and this move is not a mate-keeping move (loss >= 0.10).
    BLUNDER stays BLUNDER.
    """
    for i in range(1, len(moves)):
        prev = moves[i - 1]
        curr = moves[i]

        if curr.classification == "BLUNDER":
            continue

        mover_is_white = (curr.position_delta.color == "white")
        ep_after = expected_points(curr.eval_after, mover_is_white)
        ep_loss = curr.ep_loss if curr.ep_loss > 0.0 else max(
            0.0, expected_points(curr.eval_before, mover_is_white) - ep_after
        )
        prev_loss = prev.ep_loss if prev.ep_loss > 0.0 else max(
            0.0, expected_points(prev.eval_before, not mover_is_white) - expected_points(prev.eval_after, not mover_is_white)
        )

        # Mate score check: forced mate for the mover before curr move was played
        allowed_forced_mate = (
            curr.eval_before >= (MATE_EVAL_MAX - 100)
            if mover_is_white
            else curr.eval_before <= -(MATE_EVAL_MAX - 100)
        )

        is_miss = False

        # Case 1: Opponent error missed
        if (
            prev_loss >= 0.10
            and curr.classification in ("INACCURACY", "MISTAKE")
            and ep_after >= 0.45
        ):
            is_miss = True

        # Case 2: Forced mate allowed by opponent, but mover failed to keep mate
        if allowed_forced_mate and ep_loss >= 0.10:
            is_miss = True

        if is_miss:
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
