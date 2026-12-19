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
from backend.models import ConceptMatch, MoveAnalysisSchema, PositionDelta, StockfishResult

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}

PIECE_NAME_VALUES = {
    "pawn": 1,
    "knight": 3,
    "bishop": 3,
    "rook": 5,
    "queen": 9,
    "king": 0,
}


def is_minor_or_major_sacrifice(
    delta: PositionDelta,
    fen_before: str = "",
    pv_after: Optional[List[str]] = None,
    **kwargs,
) -> bool:
    """Detects whether a move genuinely sacrifices a minor or major piece.

    A move is a piece sacrifice ONLY IF:
    - It involves giving up a minor or major piece (knight, bishop, rook, queen — never a pawn).
    - The net material offered or conceded is at least 2 points (e.g. minor piece for <= 1 pawn,
      exchange sacrifice of rook for minor piece or <= 1 pawn, queen sacrifice).
    - Defended equal trades (e.g. knight attacked by bishop where mover can recapture) are strictly excluded.
    - Verified either:
      1) By placing the minor/major piece en prise on the board (undefended or attacked by a strictly lower piece with >=2 pt difference).
      2) In the engine continuation (pv_after) where mover loses a minor/major piece and remains net down >= 2.
      3) By leaving another friendly minor/major piece en prise on the board as a deliberate sacrifice.
    """
    p_val = PIECE_NAME_VALUES.get(delta.piece_moved, 0)
    cap_val = PIECE_NAME_VALUES.get(delta.captured_piece or "", 0)
    net_val = p_val - cap_val

    # If fen_before is available, perform full board and move verification
    if fen_before:
        try:
            b_before = chess.Board(fen_before)
            move_obj = chess.Move.from_uci(delta.move_uci)
            if move_obj in b_before.legal_moves:
                mover = b_before.turn
                opp = not mover
                b_after = b_before.copy()
                b_after.push(move_obj)

                # Check 1: The moved piece is a minor or major piece offered en prise
                if delta.piece_moved in ("knight", "bishop", "rook", "queen") and net_val >= 2:
                    to_sq = move_obj.to_square
                    legal_opp_caps = [m for m in b_after.legal_moves if m.to_square == to_sq]
                    if legal_opp_caps:
                        my_defs = b_after.attackers(mover, to_sq)
                        if len(my_defs) == 0:
                            return True
                        # Defended: only a sacrifice if an enemy attacker has strictly lower value by >= 2
                        min_opp_val = min(
                            PIECE_VALUES.get(b_after.piece_at(m.from_square).piece_type, 0)
                            for m in legal_opp_caps
                            if b_after.piece_at(m.from_square)
                        )
                        if (p_val - min_opp_val) >= 2:
                            return True

                # Check 2: PV continuation line verification
                if pv_after:
                    curr = b_after.copy()
                    mover_lost_major = False
                    for u in pv_after[:8]:
                        try:
                            pm = chess.Move.from_uci(u)
                            if pm not in curr.legal_moves:
                                break
                            if curr.turn == opp:
                                captured = curr.piece_at(pm.to_square)
                                if (
                                    captured
                                    and captured.color == mover
                                    and captured.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
                                ):
                                    mover_lost_major = True
                            curr.push(pm)
                        except Exception:
                            break

                    if mover_lost_major:
                        mover_mat_before = sum(PIECE_VALUES.get(p.piece_type, 0) for p in b_before.piece_map().values() if p.color == mover)
                        opp_mat_before = sum(PIECE_VALUES.get(p.piece_type, 0) for p in b_before.piece_map().values() if p.color == opp)
                        mover_mat_settled = sum(PIECE_VALUES.get(p.piece_type, 0) for p in curr.piece_map().values() if p.color == mover)
                        opp_mat_settled = sum(PIECE_VALUES.get(p.piece_type, 0) for p in curr.piece_map().values() if p.color == opp)
                        net_deficit = (mover_mat_before - opp_mat_before) - (mover_mat_settled - opp_mat_settled)
                        if net_deficit >= 2:
                            return True

                # Check 3: Another friendly minor/major piece left undefended on the board
                for sq, p in b_after.piece_map().items():
                    if sq == move_obj.to_square:
                        continue
                    if p.color == mover and p.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
                        legal_opp_caps = [m for m in b_after.legal_moves if m.to_square == sq]
                        if not legal_opp_caps:
                            continue
                        my_defs = b_after.attackers(mover, sq)
                        p_val_sq = PIECE_VALUES[p.piece_type]
                        if len(my_defs) == 0:
                            defs_before = b_before.attackers(mover, sq)
                            opp_before = b_before.attackers(opp, sq)
                            if len(defs_before) > 0 or len(opp_before) == 0:
                                return True
                        else:
                            min_opp_val = min(
                                PIECE_VALUES.get(b_after.piece_at(m.from_square).piece_type, 0)
                                for m in legal_opp_caps
                                if b_after.piece_at(m.from_square)
                            )
                            if (p_val_sq - min_opp_val) >= 2:
                                return True
        except Exception:
            pass

    # Fallback when fen_before is missing (e.g. mocked/delta-only tests)
    if delta.piece_moved in ("knight", "bishop", "rook", "queen") and net_val >= 2:
        if delta.moved_piece_attacked:
            if delta.moved_piece_defender_count_after == 0:
                return True
            if (
                delta.moved_piece_attacker_value is not None
                and (p_val - delta.moved_piece_attacker_value) >= 2
            ):
                return True

    # Fallback to sacrifice_points if explicitly provided in kwargs or delta
    sac_pts = getattr(delta, "sacrifice_points", kwargs.get("sacrifice_points", 0))
    if sac_pts >= 2 and delta.piece_moved in ("knight", "bishop", "rook", "queen"):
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

    # 2. BRILLIANT:
    # - (is_best_move or loss <= 0.025): engine top or near-best move; eval did not change drastically
    # - a genuine sacrifice of a minor or major piece (knight, bishop, rook, queen — never a pawn)
    # - not a plain recapture
    # - mover EP after the move >= 0.45 (mover is not in a bad/losing position)
    # - mover EP before the move < 0.90 (mover was not overwhelmingly winning already)
    is_real_sacrifice = is_minor_or_major_sacrifice(
        delta=delta,
        fen_before=fen_before,
        pv_after=stockfish_after.pv,
        **kwargs,
    )

    if (
        (is_best_move or loss <= 0.025)
        and is_real_sacrifice
        and not is_recapture
        and legal_moves_count > 1
        and expected_points(stockfish_after.eval, mover_is_white, player_rating) >= 0.45
        and ep_before < 0.90
    ):
        return "BRILLIANT", "Extraordinary piece sacrifice creating a decisive tactical advantage."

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
