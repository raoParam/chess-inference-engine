"""Lightweight Chess Engine (~2000 Elo Target).

Layer: Layer 1 — Facts & Engine Computation
Responsibility: High-performance, 100% in-process chess engine utilizing Negamax Alpha-Beta search,
Zobrist Transposition Table, PeSTO tapered evaluation (MG/EG), MVV-LVA move ordering, Killer Moves,
History Heuristic, Quiescence Search with Delta Pruning, and Iterative Deepening.

Provides instant sub-millisecond evaluations and serves as the fast preview engine.
"""

import logging
import time
from typing import Dict, List, Optional, Tuple

import chess
import chess.polyglot

from backend.models import StockfishResult

logger = logging.getLogger(__name__)

# Value Constants (Centipawns)
MATE_SCORE: int = 30000
MATE_THRESHOLD: int = 28000
INFINITY: int = 40000

# Piece Base Values
PIECE_VALUES_MG: Dict[chess.PieceType, int] = {
    chess.PAWN: 82,
    chess.KNIGHT: 337,
    chess.BISHOP: 365,
    chess.ROOK: 477,
    chess.QUEEN: 1025,
    chess.KING: 20000,
}

PIECE_VALUES_EG: Dict[chess.PieceType, int] = {
    chess.PAWN: 94,
    chess.KNIGHT: 281,
    chess.BISHOP: 297,
    chess.ROOK: 512,
    chess.QUEEN: 936,
    chess.KING: 20000,
}

# PeSTO Piece-Square Tables (Middlegame and Endgame)
MG_PAWN_TABLE = [
      0,   0,   0,   0,   0,   0,   0,   0,
     98, 134,  61,  95,  68, 126,  34, -11,
     -6,   7,  26,  31,  65,  56,  25, -20,
    -14,  13,   6,  21,  23,  12,  17, -23,
    -27,  -2,  -5,  12,  17,   6,  10, -25,
    -26,  -4,  -4, -10,   3,   3,  33, -12,
    -35,  -1, -20, -23, -15,  24,  38, -22,
      0,   0,   0,   0,   0,   0,   0,   0,
]

EG_PAWN_TABLE = [
      0,   0,   0,   0,   0,   0,   0,   0,
    178, 173, 158, 134, 147, 132, 165, 187,
     94, 100,  85,  67,  56,  53,  82,  84,
     32,  24,  13,   5,  -2,   4,  17,  17,
     13,   9,  -3,  -7,  -7,  -8,   3,  -1,
      4,   7,  -6,   1,   0,  -5,  -1,  -8,
     13,   8,   8, -10,   7,   2, -10,  -5,
      0,   0,   0,   0,   0,   0,   0,   0,
]

MG_KNIGHT_TABLE = [
   -167, -89, -34, -49,  61, -97, -15, -107,
    -73, -41,  72,  36,  23,  62,   7,  -17,
    -47,  60,  37,  65,  84, 129,  73,   44,
     -9,  17,  19,  53,  37,  69,  18,   22,
    -13,   4,  16,  13,  28,  19,  21,   -8,
    -23,  -9,  12,  10,  19,  17,  25,  -16,
    -29, -53, -12,  -3,  -1,  18, -14,  -19,
   -105, -21, -58, -33, -17, -28, -19,  -23,
]

EG_KNIGHT_TABLE = [
    -58, -38, -13, -28, -31, -27, -63, -99,
    -25,  -8, -25,  -2,  -9, -25, -24, -52,
    -24, -20,  10,   9,  -1,  -9, -19, -41,
    -17,   3,  22,  22,  22,  11,   8, -18,
    -18,  -6,  16,  25,  16,  17,   4, -18,
    -23,  -3,  -1,  15,  10,  -3, -20, -22,
    -42, -20, -10,  -5,  -2, -20, -23, -44,
    -29, -51, -23, -15, -22, -18, -50, -64,
]

MG_BISHOP_TABLE = [
    -29,   4, -82, -37, -25, -42,   7,  -8,
    -26,  16, -18, -13,  30,  59,  18, -47,
    -16,  37,  43,  40,  35,  50,  37,  -2,
     -4,   5,  19,  50,  37,  37,   7,  -2,
     -6,  13,  13,  26,  34,  12,  10,   4,
      0,  15,  15,  15,  14,  27,  18,  10,
      4,  15,  16,   0,   7,  21,  33,   1,
    -33,  -3, -14, -21, -13, -12, -39, -21,
]

EG_BISHOP_TABLE = [
    -14, -21, -11,  -8,  -7,  -9, -17, -24,
     -8,  -4,   7, -12,  -3, -13,  -4, -14,
      2,  -8,   0,  -1,  -2,   6,   0,   4,
     -3,   9,  12,   9,  14,  10,   3,   2,
     -6,   3,  13,  19,   7,  10,  -3,  -9,
    -12,  -3,   8,  10,  13,   3,  -7, -15,
    -14, -18,  -7,  -1,   4,  -9, -15, -27,
    -23,  -9, -23,  -5,  -9, -16,  -5, -17,
]

MG_ROOK_TABLE = [
     32,  42,  32,  51,  63,   9,  31,  43,
     27,  32,  58,  62,  80,  67,  26,  44,
     -5,  19,  26,  36,  17,  45,  61,  16,
    -24, -11,   7,  26,  24,  35,  -8, -20,
    -36, -26, -12,  -1,   9,  -7,   6, -23,
    -45, -25, -16, -17,   3,   0,  -5, -33,
    -44, -16, -20,  -9,  -1,  11,  -6, -71,
    -19, -13,   1,  17,  16,   7, -37, -26,
]

EG_ROOK_TABLE = [
     13,  10,  18,  15,  12,  12,   8,   5,
     11,  13,  13,  11,  -3,   3,   8,   3,
      7,   7,   7,   5,   4,  -3,  -5,  -3,
      4,   3,  13,   1,   2,   1,  -1,   2,
      3,   5,   8,   4,  -5,  -6,  -8, -11,
     -4,   0,  -5,  -1,  -7, -12,  -8, -16,
     -6,  -6,   0,   2,  -9,  -9, -11,  -3,
     -9,   2,   3,  -1,  -5, -13,   4, -20,
]

MG_QUEEN_TABLE = [
    -28,   0,  29,  12,  59,  44,  43,  45,
    -24, -39,  -5,   1, -16,  57,  28,  54,
    -13, -17,   7,   8,  29,  56,  47,  57,
    -27, -27, -16, -16,  -1,  17,  -2,   1,
     -9, -26,  -9, -10,  -2,  -4,   3,  -3,
    -14,   2, -11,  -2,  -5,   2,  14,   5,
    -35,  -8,  11,   2,   8,  15,  -3,   1,
     -1, -18,  -9,  10, -15, -25, -48, -18,
]

EG_QUEEN_TABLE = [
     -9,  22,  22,  27,  27,  19,  10,  20,
    -17,  20,  32,  41,  58,  25,  30,   0,
     -20,  6,   9,  49,  47,  35,  19,   9,
      3,  22,  24,  45,  57,  40,  57,  36,
    -18,  28,  19,  47,  31,  34,  39,  18,
    -16, -27,  15,   6,   9,  17,  10,   5,
    -22, -23, -30, -16, -16, -23, -36, -32,
    -33, -28, -22, -43,  -5, -32, -20, -41,
]

MG_KING_TABLE = [
    -65,  23,  16, -15, -56, -34,   2,  13,
     29,  -1, -20,  -7,  -8,  -4, -38, -29,
     -9,  24,   2, -16, -20,   6,  22, -22,
    -17, -20, -12, -27, -30, -25, -14, -36,
    -49,  -1, -27, -39, -46, -44, -33, -51,
    -14, -14, -22, -46, -44, -30, -15, -27,
      1,   7,  -8, -64, -43, -16,   9,   8,
    -15,  36,  12, -54,   8, -28,  24,  14,
]

EG_KING_TABLE = [
    -74, -35, -18, -18, -11,  15,   4, -17,
    -12,  17,  14,  17,  17,  38,  23,  11,
     10,  17,  23,  15,  20,  45,  44,  13,
     -8,  22,  24,  27,  26,  33,  26,   3,
    -18,  -4,  21,  24,  27,  23,   9, -11,
    -19,  -3,  11,  21,  23,  16,   7,  -9,
    -27, -11,   4,  13,  14,   4,  -5, -17,
    -53, -34, -21, -11, -28, -14, -24, -43,
]

MG_TABLES = {
    chess.PAWN: MG_PAWN_TABLE,
    chess.KNIGHT: MG_KNIGHT_TABLE,
    chess.BISHOP: MG_BISHOP_TABLE,
    chess.ROOK: MG_ROOK_TABLE,
    chess.QUEEN: MG_QUEEN_TABLE,
    chess.KING: MG_KING_TABLE,
}

EG_TABLES = {
    chess.PAWN: EG_PAWN_TABLE,
    chess.KNIGHT: EG_KNIGHT_TABLE,
    chess.BISHOP: EG_BISHOP_TABLE,
    chess.ROOK: EG_ROOK_TABLE,
    chess.QUEEN: EG_QUEEN_TABLE,
    chess.KING: EG_KING_TABLE,
}

# Transposition Table Entry Flags
TT_EXACT = 0
TT_LOWERBOUND = 1
TT_UPPERBOUND = 2


class TranspositionTable:
    """Bounded in-memory Transposition Table using 64-bit Zobrist keys."""

    def __init__(self, max_entries: int = 262144) -> None:
        self.max_entries = max_entries
        self.table: Dict[int, Tuple[int, int, int, Optional[chess.Move]]] = {}

    def get(self, key: int) -> Optional[Tuple[int, int, int, Optional[chess.Move]]]:
        """Returns (depth, score, flag, best_move) or None."""
        return self.table.get(key)

    def store(
        self,
        key: int,
        depth: int,
        score: int,
        flag: int,
        best_move: Optional[chess.Move],
    ) -> None:
        """Stores or updates entry if replacement strategy permits."""
        if len(self.table) >= self.max_entries and key not in self.table:
            self.table.clear()
        self.table[key] = (depth, score, flag, best_move)

    def clear(self) -> None:
        self.table.clear()


MAX_DEPTH: int = 20


class LightweightEngine:
    """Lightweight 2000-Elo Tactical Chess Engine in pure Python.

    Features:
        - PeSTO Tapered Evaluation (Middlegame / Endgame)
        - Negamax Alpha-Beta with Transposition Table
        - Principal Variation Search (PVS) with Null-Window verification
        - Null Move Pruning (NMP)
        - Quiescence Search with Stand-Pat Delta Pruning
        - MVV-LVA Capture Ordering + Killer Moves + History Heuristic
        - Iterative Deepening with strict time caps
    """

    NULL_MOVE_R: int = 2
    MAX_DEPTH: int = 20

    def __init__(self, null_move_r: int = 2) -> None:
        self.tt = TranspositionTable()
        self.killer_moves: Dict[int, List[chess.Move]] = {}
        self.history_table: Dict[Tuple[int, int], int] = {}
        self.nodes_evaluated = 0
        self.null_move_r = null_move_r

    def clear_search_memory(self) -> None:
        """Resets dynamic search heuristics between moves."""
        self.killer_moves.clear()
        self.history_table.clear()
        self.nodes_evaluated = 0

    def evaluate(self, board: chess.Board) -> int:
        """Calculates tapered static evaluation score from the active side's perspective in centipawns."""
        self.nodes_evaluated += 1

        if board.is_checkmate():
            return -MATE_SCORE
        if board.is_stalemate() or board.is_insufficient_material():
            return 0

        mg_white = 0
        mg_black = 0
        eg_white = 0
        eg_black = 0
        game_phase = 0

        phase_weights = {
            chess.KNIGHT: 1,
            chess.BISHOP: 1,
            chess.ROOK: 2,
            chess.QUEEN: 4,
        }

        # Piece evaluation via bitboards
        for ptype in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING):
            weight = phase_weights.get(ptype, 0)

            # White pieces
            for square in board.pieces(ptype, chess.WHITE):
                game_phase += weight
                sq_idx = chess.square_mirror(square)
                mg_white += PIECE_VALUES_MG[ptype] + MG_TABLES[ptype][sq_idx]
                eg_white += PIECE_VALUES_EG[ptype] + EG_TABLES[ptype][sq_idx]

            # Black pieces
            for square in board.pieces(ptype, chess.BLACK):
                game_phase += weight
                mg_black += PIECE_VALUES_MG[ptype] + MG_TABLES[ptype][square]
                eg_black += PIECE_VALUES_EG[ptype] + EG_TABLES[ptype][square]

        # Bishop Pair bonus
        if len(board.pieces(chess.BISHOP, chess.WHITE)) >= 2:
            mg_white += 30
            eg_white += 30
        if len(board.pieces(chess.BISHOP, chess.BLACK)) >= 2:
            mg_black += 30
            eg_black += 30

        # Mobility bonus
        legal_move_count = len(list(board.pseudo_legal_moves))
        if board.turn == chess.WHITE:
            mg_white += legal_move_count * 2
            eg_white += legal_move_count * 3
        else:
            mg_black += legal_move_count * 2
            eg_black += legal_move_count * 3

        phase = min(24, max(0, game_phase))
        mg_score = mg_white - mg_black
        eg_score = eg_white - eg_black

        tapered_eval = (mg_score * phase + eg_score * (24 - phase)) // 24
        return tapered_eval if board.turn == chess.WHITE else -tapered_eval

    def _score_move(
        self,
        board: chess.Board,
        move: chess.Move,
        tt_move: Optional[chess.Move],
        ply: int,
    ) -> int:
        """Assigns an ordering score to a candidate move."""
        if move == tt_move:
            return 1000000

        # Captures: MVV-LVA
        if board.is_capture(move):
            victim_type = board.piece_type_at(move.to_square) or chess.PAWN
            attacker_type = board.piece_type_at(move.from_square) or chess.PAWN
            victim_val = PIECE_VALUES_MG.get(victim_type, 100)
            attacker_val = PIECE_VALUES_MG.get(attacker_type, 100)
            score = 100000 + (victim_val * 10 - attacker_val)
            return score

        # Queen Promotion
        if move.promotion == chess.QUEEN:
            return 90000

        # Killer Moves
        killers = self.killer_moves.get(ply, [])
        if move in killers:
            return 80000 - killers.index(move) * 5000

        # History Heuristic
        hist_score = self.history_table.get((move.from_square, move.to_square), 0)
        return min(10000, hist_score)

    def _order_moves(
        self,
        board: chess.Board,
        moves: List[chess.Move],
        tt_move: Optional[chess.Move],
        ply: int,
    ) -> List[chess.Move]:
        """Sorts legal moves according to heuristics."""
        scored_moves = [
            (self._score_move(board, m, tt_move, ply), m)
            for m in moves
        ]
        scored_moves.sort(key=lambda x: x[0], reverse=True)
        return [m for _, m in scored_moves]

    def _quiescence(
        self,
        board: chess.Board,
        alpha: int,
        beta: int,
        ply: int,
        deadline: float,
    ) -> int:
        """Quiescence search resolving tactical captures."""
        if (self.nodes_evaluated % 1024 == 0) and time.time() >= deadline:
            return self.evaluate(board)

        stand_pat = self.evaluate(board)
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        # Delta pruning
        delta_margin = 900
        if stand_pat + delta_margin < alpha and not board.is_check():
            return alpha

        capture_moves = list(board.generate_legal_captures())
        ordered_captures = self._order_moves(board, capture_moves, None, ply)

        for move in ordered_captures:
            board.push(move)
            score = -self._quiescence(board, -beta, -alpha, ply + 1, deadline)
            board.pop()

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    def _negamax(
        self,
        board: chess.Board,
        depth: int,
        alpha: int,
        beta: int,
        ply: int,
        deadline: float,
    ) -> int:
        """Negamax Alpha-Beta search with TT, PVS, Null Move Pruning, and move ordering."""
        if (self.nodes_evaluated % 1024 == 0) and time.time() >= deadline:
            return self.evaluate(board)

        zobrist_key = chess.polyglot.zobrist_hash(board)
        tt_entry = self.tt.get(zobrist_key)
        tt_move = None

        if tt_entry is not None:
            tt_depth, tt_score, tt_flag, tt_best_move = tt_entry
            tt_move = tt_best_move
            if tt_depth >= depth:
                if tt_flag == TT_EXACT:
                    return tt_score
                if tt_flag == TT_LOWERBOUND and tt_score >= beta:
                    return tt_score
                if tt_flag == TT_UPPERBOUND and tt_score <= alpha:
                    return tt_score

        if depth <= 0:
            return self._quiescence(board, alpha, beta, ply, deadline)

        legal_moves = list(board.legal_moves)
        if not legal_moves:
            if board.is_check():
                return -MATE_SCORE + ply
            return 0

        # Null Move Pruning (NMP)
        has_major_pieces = bool(
            board.pieces(chess.KNIGHT, board.turn)
            | board.pieces(chess.BISHOP, board.turn)
            | board.pieces(chess.ROOK, board.turn)
            | board.pieces(chess.QUEEN, board.turn)
        )
        if depth >= 3 and not board.is_check() and has_major_pieces:
            board.push(chess.Move.null())
            null_score = -self._negamax(
                board,
                depth - 1 - self.null_move_r,
                -beta,
                -beta + 1,
                ply + 1,
                deadline,
            )
            board.pop()
            if null_score >= beta:
                return beta

        ordered_moves = self._order_moves(board, legal_moves, tt_move, ply)
        best_score = -INFINITY
        best_move: Optional[chess.Move] = None
        orig_alpha = alpha

        for i, move in enumerate(ordered_moves):
            board.push(move)
            if i == 0:
                # Principal Variation: full window search on first move
                score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, deadline)
            else:
                # Null window search on subsequent moves
                score = -self._negamax(board, depth - 1, -alpha - 1, -alpha, ply + 1, deadline)
                if score > alpha:
                    # Re-search with full window if score could improve alpha
                    score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1, deadline)
            board.pop()

            if score > best_score:
                best_score = score
                best_move = move

            if score > alpha:
                alpha = score
                if alpha >= beta:
                    if not board.is_capture(move):
                        killers = self.killer_moves.setdefault(ply, [])
                        if move not in killers:
                            killers.insert(0, move)
                            if len(killers) > 2:
                                killers.pop()
                        hkey = (move.from_square, move.to_square)
                        self.history_table[hkey] = self.history_table.get(hkey, 0) + depth * depth
                    break

        if best_score <= orig_alpha:
            flag = TT_UPPERBOUND
        elif best_score >= beta:
            flag = TT_LOWERBOUND
        else:
            flag = TT_EXACT

        self.tt.store(zobrist_key, depth, best_score, flag, best_move)
        return best_score

    def search(
        self,
        board: chess.Board,
        max_depth: int = 5,
        time_limit: float = 0.05,
    ) -> Tuple[Optional[chess.Move], float, List[str], Optional[int]]:
        """Executes Iterative Deepening Negamax search."""
        self.clear_search_memory()
        start_time = time.time()
        deadline = start_time + time_limit

        best_move: Optional[chess.Move] = None
        best_score = 0
        mate_in: Optional[int] = None

        legal_moves = list(board.legal_moves)
        if not legal_moves:
            return None, 0.0, [], 0 if board.is_check() else None

        best_move = legal_moves[0]

        effective_depth = min(max_depth, self.MAX_DEPTH)
        for d in range(1, effective_depth + 1):
            if time.time() >= deadline:
                break

            iter_best_move: Optional[chess.Move] = None
            iter_best_score = -INFINITY
            alpha = -INFINITY
            beta = INFINITY
            completed = True

            ordered_moves = self._order_moves(board, legal_moves, best_move, 0)

            for move in ordered_moves:
                if (self.nodes_evaluated % 1024 == 0) and time.time() >= deadline:
                    completed = False
                    break

                board.push(move)
                if board.is_checkmate():
                    score = MATE_SCORE - 1
                elif board.is_stalemate() or board.is_insufficient_material():
                    score = 0
                else:
                    score = -self._negamax(board, d - 1, -beta, -alpha, 1, deadline)
                board.pop()

                if score > iter_best_score:
                    iter_best_score = score
                    iter_best_move = move

                if score > alpha:
                    alpha = score

            if (completed or d == 1) and iter_best_move is not None:
                best_move = iter_best_move
                best_score = iter_best_score

            if abs(best_score) >= MATE_THRESHOLD:
                mate_plies = MATE_SCORE - abs(best_score)
                mate_in = max(1, (mate_plies + 1) // 2)
                if best_score < 0:
                    mate_in = -mate_in
                break

        pv_list: List[str] = [best_move.uci()] if best_move else []
        temp_board = board.copy()
        if best_move:
            temp_board.push(best_move)
            for _ in range(5):
                if temp_board.is_game_over():
                    break
                k = chess.polyglot.zobrist_hash(temp_board)
                entry = self.tt.get(k)
                if entry and entry[3] and entry[3] in temp_board.legal_moves:
                    pv_list.append(entry[3].uci())
                    temp_board.push(entry[3])
                else:
                    break

        if mate_in is not None:
            if board.turn == chess.BLACK:
                mate_in = -mate_in
            dist = min(99, abs(mate_in))
            eval_score = (999.0 - dist) if mate_in > 0 else -(999.0 - dist)
        else:
            # Tapered score from White's perspective
            eval_score = round(best_score / 100.0, 2)
            if board.turn == chess.BLACK:
                eval_score = -eval_score

        return best_move, eval_score, pv_list, mate_in


_LIGHTWEIGHT_ENGINE = LightweightEngine()


def analyze_lightweight(
    fen: str,
    depth: int = 5,
    time_limit: float = 0.05,
) -> StockfishResult:
    """Entry point: analyzes position using the built-in lightweight engine."""
    board = chess.Board(fen)

    if board.is_checkmate():
        eval_val = -999.0 if board.turn == chess.WHITE else 999.0
        return StockfishResult(eval=eval_val, best_move="", pv=[], depth=depth, mate_in=0)

    if board.is_stalemate() or board.is_insufficient_material():
        return StockfishResult(eval=0.0, best_move="", pv=[], depth=depth, mate_in=None)

    best_move, score_pawns, pv, mate_in = _LIGHTWEIGHT_ENGINE.search(
        board, max_depth=depth, time_limit=time_limit
    )

    best_move_san = ""
    if best_move:
        try:
            best_move_san = board.san(best_move)
        except Exception as exc:
            logger.debug(
                "SAN conversion failed for move %s on position %s: %s; falling back to UCI",
                best_move,
                board.fen(),
                exc,
            )
            best_move_san = best_move.uci()

    return StockfishResult(
        eval=score_pawns,
        best_move=best_move_san,
        pv=pv,
        depth=depth,
        mate_in=mate_in,
    )
