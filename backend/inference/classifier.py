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
from backend.evidence.timeline import material_balance, see
from backend.models import ConceptMatch, MoveAnalysisSchema, PositionDelta, StockfishResult

SACRIFICIAL_PIECES = {chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN}
MIN_SACRIFICE_POINTS = 2
BRILLIANT_MAX_EP_LOSS = 0.025
BRILLIANT_MIN_EP = 0.45
OVERWHELMING_EP = 0.90
CRITICAL_EP_GAP = 0.10


def is_minor_or_major_sacrifice(
    delta: PositionDelta,
    fen_before: str = "",
    pv_after: Optional[List[str]] = None,
    **kwargs,
) -> bool:
    """Verify a genuine material offer after the played move.

    Only actual legal opposing captures can accept the offer. Count the material
    already gained by the played move and any profitable recapture on the offered
    square, so a winning exchange or an equal trade is not a sacrifice.
    For a previously exposed stationary piece, require the supplied reply to
    accept the offer, a newly increased risk, or a discovered check by that piece.
    """
    if not fen_before:
        return False
    try:
        before = chess.Board(fen_before)
        move = chess.Move.from_uci(delta.move_uci)
        if not before.is_valid() or move not in before.legal_moves:
            return False
    except ValueError:
        return False

    mover = before.turn
    after = before.copy(stack=False)
    after.push(move)
    initial_balance = material_balance(before, mover)
    after_balance = material_balance(after, mover)
    demonstrated_reply = None
    if pv_after:
        try:
            demonstrated_reply = after.parse_san(pv_after[0])
        except ValueError:
            pass

    for capture in after.generate_legal_captures():
        victim = after.piece_at(capture.to_square)
        if victim is None or victim.color != mover or victim.piece_type not in SACRIFICIAL_PIECES:
            continue
        accepted = after.copy(stack=False)
        accepted.push(capture)
        # A sound recapture may reduce or erase the material offered.
        settled_balance = material_balance(accepted, mover) + max(0, see(accepted, capture.to_square, mover))
        concession = initial_balance - settled_balance
        if concession < MIN_SACRIFICE_POINTS:
            continue

        if (capture.to_square != move.to_square and capture != demonstrated_reply
                and capture.to_square not in after.checkers()):
            # A piece already hanging for the same amount is not a newly
            # created sacrifice simply because an unrelated move was played.
            previous_risk = max(0, see(before, capture.to_square, not mover))
            current_risk = after_balance - settled_balance
            if current_risk <= previous_risk:
                continue
        return True
    return False


def expected_points(pawns: float, mover_is_white: bool, player_rating: Optional[int] = None) -> float:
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
    # A bounded logistic approximation. Lower-rated players convert advantages
    # less reliably; the default reproduces our established calibration.
    rating = max(400, min(2800, player_rating or 1600))
    slope = 0.00368208 * (0.75 + (rating - 400) / 4800)
    return 1.0 / (1.0 + math.exp(-slope * cp))


def move_expected_points(delta, before: StockfishResult, after: StockfishResult, player_rating=None):
    """Prefer comparable scores from the same root search when available."""
    white = delta.color == "white"
    played_score = before.candidate_evals.get(delta.move_uci, after.eval)
    if delta.move_uci == before.best_move or delta.move_san == before.best_move or (
        before.pv and delta.move_uci == before.pv[0]
    ):
        played_score = before.eval
    return expected_points(before.eval, white, player_rating), expected_points(played_score, white, player_rating)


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
    player_rating = kwargs.get("player_rating")
    ep_before, ep_after = move_expected_points(delta, stockfish_before, stockfish_after, player_rating)
    loss = max(0.0, ep_before - ep_after)

    best_candidates = set()
    if stockfish_before.best_move:
        best_candidates.add(stockfish_before.best_move.strip())
    if stockfish_before.pv:
        best_candidates.add(stockfish_before.pv[0].strip())

    is_best_move = bool(
        best_candidates
        and (
            delta.move_san in best_candidates
            or delta.move_uci in best_candidates
        )
    )
    has_engine_eval = (stockfish_before.depth > 0 or bool(best_candidates))

    # 1. BOOK: unchanged
    if delta.move_san == "BOOK" or stockfish_before.best_move == "BOOK":
        return "BOOK", "Move matches known opening theory."

    if not has_engine_eval:
        return "GOOD", "A standard developing move."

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

    # Brilliant requires a real legal offer and a sound result. The second
    # choice matters when the best move is already overwhelmingly winning.
    actual_ep = expected_points(stockfish_after.eval, mover_is_white, player_rating)
    alternatives = [expected_points(score, mover_is_white, player_rating)
                    for score in stockfish_before.alt_evals]
    second_ep = max(alternatives) if alternatives else None
    essential_sacrifice = (
        is_best_move and second_ep is not None and second_ep < OVERWHELMING_EP
        and ep_before - second_ep >= CRITICAL_EP_GAP
    )
    mate_before = (stockfish_before.eval if mover_is_white else -stockfish_before.eval) >= MATE_EVAL_MAX - 100
    mate_after = (stockfish_after.eval if mover_is_white else -stockfish_after.eval) >= MATE_EVAL_MAX - 100
    preserves_advantage = (
        loss <= BRILLIANT_MAX_EP_LOSS
        and ep_before - actual_ep <= BRILLIANT_MAX_EP_LOSS
        and actual_ep >= BRILLIANT_MIN_EP
        and (not mate_before or mate_after)
        and stockfish_after.depth > 0
    )

    if (
        preserves_advantage
        and not is_recapture
        and legal_moves_count > 1
        and (ep_before < OVERWHELMING_EP or essential_sacrifice)
        and is_minor_or_major_sacrifice(delta, fen_before, stockfish_after.pv)
    ):
        return "BRILLIANT", "Extraordinary piece sacrifice that preserves the advantage."

    # 3. GREAT:
    # - (is_best_move or loss <= 0.025)
    # - only move that balances/maintains evaluation while all other engine lines lead to a bad position
    # - gap between best and 2nd-best alt_evals EP >= 0.15, or best maintains balance (>= 0.45) while 2nd-best drops to bad position (<= 0.35)
    # - mover EP before < 0.95 (not trivially winning already)
    # - more than one legal move exists, and it is not a simple recapture
    if (
        (is_best_move or loss <= 0.025)
        and not is_recapture
        and legal_moves_count > 1
        and ep_before < 0.95
        and bool(stockfish_before.alt_evals)
    ):
        ep_best = ep_before
        ep_second = max(expected_points(score, mover_is_white, player_rating) for score in stockfish_before.alt_evals)
        gap = ep_best - ep_second
        if ep_best >= 0.45 and (gap >= 0.15 or (ep_second <= 0.35 and gap >= 0.08)):
            return "GREAT", "The only move that maintains the advantage."

    # 4. BEST: engine top move (or loss <= 0.001)
    if is_best_move or (
        loss <= 0.001 and delta.move_uci in stockfish_before.candidate_evals
    ):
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


def missed_opportunity(classification, before, after, loss, prev_loss, mover_is_white, player_rating=None):
    """Recognize a missed newly available winning opportunity."""
    if classification not in ("INACCURACY", "MISTAKE") or prev_loss < 0.10:
        return False
    ep_before = expected_points(before, mover_is_white, player_rating)
    ep_after = expected_points(after, mover_is_white, player_rating)
    # The opportunity must have crossed into a winning range, then been lost.
    # A forced mate is a stronger opportunity than a general advantage.
    forced_mate = ep_before == 1.0
    return (forced_mate and loss >= 0.10) or (
        ep_before >= 0.65 and ep_before - prev_loss < 0.65 and ep_after < 0.60 and loss >= 0.05
    )


def apply_miss_labels(moves: List[MoveAnalysisSchema]) -> List[MoveAnalysisSchema]:
    """Apply missed opportunities to existing analyses."""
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

        if missed_opportunity(curr.classification, curr.eval_before, curr.eval_after,
                              ep_loss, prev_loss, mover_is_white):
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
            "skewer": "It executes a tactical skewer, attacking two aligned enemy pieces.",
            "passed_pawn": "It creates and advances a passed pawn toward promotion.",
            "isolated_pawn": "It avoids isolated pawn weaknesses and preserves structure.",
            "weakened_king_shelter": "It safeguards the king's pawn shelter against enemy threats.",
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
