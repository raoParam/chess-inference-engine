"""Famous Checkmate & Tactical Pattern Detection Engine.

Layer: Layer 2 — Tactical & Pattern Recognition
Responsibility: Identifies famous chess checkmate patterns and tactical motifs
(Smothered Mate, Back-Rank Mate, Arabian Mate, Anastasia's Mate, Boden's Mate,
Hook Mate, Greek Gift, Scholar's Mate, Fool's Mate, Dovetail Mate, etc.)
and annotates them with historical and tactical coaching context.
"""

import json
import logging
import os
from typing import Dict, List, Optional, Tuple

import chess

logger = logging.getLogger(__name__)

from backend.models import ConceptMatch, PositionDelta, StockfishResult

KNOWLEDGE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "knowledge")
)

_PATTERNS_CACHE: Optional[Dict[str, Dict]] = None


def load_checkmate_patterns() -> Dict[str, Dict]:
    """Loads checkmate_patterns.json once and caches it in memory."""
    global _PATTERNS_CACHE
    if _PATTERNS_CACHE is None:
        p_path = os.path.join(KNOWLEDGE_DIR, "checkmate_patterns.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                _PATTERNS_CACHE = json.load(f)
        else:
            _PATTERNS_CACHE = {}
    return _PATTERNS_CACHE


def detect_checkmate_pattern(
    fen_before: str,
    move_uci: str,
    delta: PositionDelta,
) -> Optional[Tuple[str, str, str]]:
    """Detects if the played move executes a recognized historical checkmate or tactical pattern.

    Returns:
        Optional[Tuple[pattern_id, pattern_name, pattern_description]] or None.
    """
    try:
        board = chess.Board(fen_before)
        move_obj = chess.Move.from_uci(move_uci)
        board.push(move_obj)
    except Exception as exc:
        logger.debug("Failed to push move '%s' on FEN '%s': %s", move_uci, fen_before, exc)
        return None

    is_mate = board.is_checkmate()
    patterns = load_checkmate_patterns()
    mated_color = board.turn  # Color of the king in checkmate
    mover_color = not mated_color

    # -------------------------------------------------------------------
    # 1. Greek Gift Sacrifice (Bxh7+ / Bxh2+)
    # -------------------------------------------------------------------
    if (
        delta.piece_moved == "bishop"
        and delta.to_square in ("h7", "h2")
        and delta.captured_piece == "pawn"
        and delta.is_check
    ):
        p_info = patterns.get("greek_gift", {})
        return "greek_gift", p_info.get("name", "Greek Gift Sacrifice"), p_info.get("description", "")

    # Mating patterns require actual checkmate
    if not is_mate:
        return None

    mated_king_sq = board.king(mated_color)
    if mated_king_sq is None:
        return None

    mated_king_file = chess.square_file(mated_king_sq)
    mated_king_rank = chess.square_rank(mated_king_sq)

    # -------------------------------------------------------------------
    # 2. Smothered Mate (Knight mates king trapped by friendly pieces)
    # -------------------------------------------------------------------
    if delta.piece_moved == "knight":
        # Check if all surrounding squares around king are blocked by friendly pieces
        adjacent_sqs = [
            sq for sq in chess.SQUARES
            if chess.square_distance(sq, mated_king_sq) == 1
        ]
        all_blocked = True
        for sq in adjacent_sqs:
            p = board.piece_at(sq)
            if p is None or p.color != mated_color:
                all_blocked = False
                break

        if all_blocked:
            p_info = patterns.get("smothered_mate", {})
            return "smothered_mate", p_info.get("name", "Smothered Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 3. Back-Rank Mate (Rook or Queen mates along 1st or 8th rank)
    # -------------------------------------------------------------------
    if delta.piece_moved in ("rook", "queen"):
        expected_back_rank = 7 if mated_color == chess.BLACK else 0
        if mated_king_rank == expected_back_rank:
            mating_piece_sq = chess.parse_square(delta.to_square)
            if chess.square_rank(mating_piece_sq) == expected_back_rank:
                # Check if pawn shield is intact in front of king
                shield_rank = 6 if mated_color == chess.BLACK else 1
                shield_sq = chess.square(mated_king_file, shield_rank)
                shield_piece = board.piece_at(shield_sq)
                if shield_piece is not None and shield_piece.color == mated_color:
                    p_info = patterns.get("back_rank_mate", {})
                    return "back_rank_mate", p_info.get("name", "Back-Rank Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 4. Arabian Mate (Knight & Rook in corner)
    # -------------------------------------------------------------------
    if delta.piece_moved == "rook":
        corner_squares = {chess.A8, chess.H8, chess.A1, chess.H1}
        if mated_king_sq in corner_squares:
            # Check if a friendly knight supports the rook and controls flight
            knights = board.pieces(chess.KNIGHT, mover_color)
            for ksq in knights:
                if chess.square_distance(ksq, mated_king_sq) <= 2:
                    p_info = patterns.get("arabian_mate", {})
                    return "arabian_mate", p_info.get("name", "Arabian Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 5. Anastasia's Mate (Knight & Rook on edge file)
    # -------------------------------------------------------------------
    if delta.piece_moved == "rook":
        if mated_king_file in (0, 7):  # a or h file
            knights = board.pieces(chess.KNIGHT, mover_color)
            for ksq in knights:
                if chess.square_distance(ksq, mated_king_sq) == 2:
                    p_info = patterns.get("anastasia_mate", {})
                    return "anastasia_mate", p_info.get("name", "Anastasia's Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 6. Scholar's Mate (f7 or f2 rapid Queen attack in <= 5 moves)
    # -------------------------------------------------------------------
    if (
        delta.piece_moved == "queen"
        and delta.to_square in ("f7", "f2")
        and board.fullmove_number <= 5
    ):
        p_info = patterns.get("scholars_mate", {})
        return "scholars_mate", p_info.get("name", "Scholar's Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 7. Fool's Mate (e1-h4 / e8-h5 diagonal attack in <= 3 moves)
    # -------------------------------------------------------------------
    if (
        delta.piece_moved == "queen"
        and delta.to_square in ("h4", "h5")
        and board.fullmove_number <= 3
    ):
        p_info = patterns.get("fools_mate", {})
        return "fools_mate", p_info.get("name", "Fool's Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 8. Hook Mate (Rook protected by Knight, protected by Pawn)
    # -------------------------------------------------------------------
    if delta.piece_moved == "rook":
        rook_sq = chess.parse_square(delta.to_square)
        knights = board.pieces(chess.KNIGHT, mover_color)
        pawns = board.pieces(chess.PAWN, mover_color)
        for ksq in knights:
            if rook_sq in board.attacks(ksq):
                for psq in pawns:
                    if ksq in board.attacks(psq):
                        p_info = patterns.get("hook_mate", {})
                        return "hook_mate", p_info.get("name", "Hook Mate"), p_info.get("description", "")

    # -------------------------------------------------------------------
    # 9. Dovetail Mate (Queen diagonally adjacent with blocked retreat)
    # -------------------------------------------------------------------
    if delta.piece_moved == "queen":
        queen_sq = chess.parse_square(delta.to_square)
        if chess.square_distance(queen_sq, mated_king_sq) == 1:
            p_info = patterns.get("dovetail_mate", {})
            return "dovetail_mate", p_info.get("name", "Dovetail Mate"), p_info.get("description", "")

    return None
