"""Stockfish client wrapper using python-chess UCI engine interface.

Layer: Layer 1 Helper / Engine Interface
Responsibility: Interfaces with the Stockfish chess engine via chess.engine.SimpleEngine.popen_uci
to retrieve position evaluations, best moves, and principal variations.
"""

import os
import shutil
from typing import Dict, List, Optional
import chess
import chess.engine
from backend.config import (
    STOCKFISH_DEPTH,
    STOCKFISH_MULTIPV,
    STOCKFISH_PATH,
)
from backend.models import StockfishResult

MATE_EVAL_MAX: float = 999.0
DEFAULT_TIMEOUT_SECONDS: float = 10.0


def _get_stockfish_executable() -> str:
    """Resolves and validates the Stockfish executable path.

    Returns:
        Absolute or resolved path to Stockfish binary.

    Raises:
        FileNotFoundError: If Stockfish executable cannot be found at configured path or in PATH.
    """
    # 1. Direct path check
    if os.path.isabs(STOCKFISH_PATH) or os.path.exists(STOCKFISH_PATH):
        if os.path.isfile(STOCKFISH_PATH):
            return STOCKFISH_PATH

    # 2. Check system PATH
    resolved = shutil.which(STOCKFISH_PATH)
    if resolved:
        return resolved

    raise FileNotFoundError(
        f"Stockfish binary not found at '{STOCKFISH_PATH}' or in system PATH. "
        "Please ensure Stockfish is installed and set the STOCKFISH_PATH environment variable."
    )


def analyze(
    fen: str,
    depth: int = STOCKFISH_DEPTH,
    multipv: int = STOCKFISH_MULTIPV,
    time_limit: float = DEFAULT_TIMEOUT_SECONDS,
) -> StockfishResult:
    """Runs Stockfish analysis on a given FEN position.

    Inputs:
        fen: Valid FEN board position string.
        depth: Calculation search depth.
        multipv: Number of principal variations to compute.
        time_limit: Timeout in seconds for engine calculation.

    Outputs:
        StockfishResult containing evaluation in pawns (from White's perspective),
        best move in SAN, principal variation as UCI moves, search depth, and mate_in count.

    Does NOT:
        Extract human-understandable concepts or generate explanations.

    Raises:
        ValueError: If FEN string is syntactically or semantically invalid.
        FileNotFoundError: If Stockfish binary is not accessible.
        TimeoutError: If calculation exceeds time_limit.
        RuntimeError: If engine process crashes or fails.
    """
    try:
        board = chess.Board(fen)
    except Exception as exc:
        raise ValueError(f"Invalid FEN string provided: {exc}") from exc

    # Handle immediate game-over states without spawning engine
    if board.is_checkmate():
        # Side to move has no legal moves and is in check
        eval_score = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
        return StockfishResult(
            eval=eval_score,
            best_move="",
            pv=[],
            depth=depth,
            mate_in=0,
        )

    if board.is_stalemate() or board.is_insufficient_material():
        return StockfishResult(
            eval=0.0,
            best_move="",
            pv=[],
            depth=depth,
            mate_in=None,
        )

    engine_path = _get_stockfish_executable()

    try:
        with chess.engine.SimpleEngine.popen_uci(engine_path, timeout=time_limit) as engine:
            limit = chess.engine.Limit(depth=depth, time=time_limit)
            info_list = engine.analyse(board, limit=limit, multipv=multipv)

            # multipv=1 returns a single dict; multipv>1 returns a list of dicts
            primary_info = info_list[0] if isinstance(info_list, list) else info_list

            # Evaluation score from White's perspective
            score_obj = primary_info["score"].white()
            if score_obj.is_mate():
                mate_steps = score_obj.mate()
                mate_in = mate_steps
                eval_val = MATE_EVAL_MAX if (mate_steps is not None and mate_steps > 0) else -MATE_EVAL_MAX
            else:
                mate_in = None
                cp = score_obj.score()
                eval_val = round((cp if cp is not None else 0) / 100.0, 2)

            # Extract PV and Best Move in SAN
            pv_moves = primary_info.get("pv", [])
            pv_uci = [m.uci() for m in pv_moves]
            best_move_san = board.san(pv_moves[0]) if pv_moves else ""

            return StockfishResult(
                eval=eval_val,
                best_move=best_move_san,
                pv=pv_uci,
                depth=primary_info.get("depth", depth),
                mate_in=mate_in,
            )

    except TimeoutError as te:
        raise TimeoutError(f"Stockfish analysis timed out after {time_limit} seconds.") from te
    except chess.engine.EngineTerminatedError as ete:
        raise RuntimeError(f"Stockfish engine terminated unexpectedly: {ete}") from ete
    except chess.engine.EngineError as ee:
        raise RuntimeError(f"Stockfish engine error occurred: {ee}") from ee


def compare(
    fen_before: str,
    fen_after: str,
    depth: int = STOCKFISH_DEPTH,
    multipv: int = STOCKFISH_MULTIPV,
) -> Dict[str, object]:
    """Compares positions before and after a move via Stockfish.

    Inputs:
        fen_before: FEN position string prior to move.
        fen_after: FEN position string following move.
        depth: Calculation search depth.
        multipv: Number of principal variations to compute.

    Outputs:
        Dictionary containing:
            - "before": StockfishResult
            - "after": StockfishResult
            - "eval_delta": float (eval_after - eval_before)

    Does NOT:
        Make subjective value judgments or classify move quality.
    """
    result_before = analyze(fen_before, depth=depth, multipv=multipv)
    result_after = analyze(fen_after, depth=depth, multipv=multipv)
    eval_delta = round(result_after.eval - result_before.eval, 2)

    return {
        "before": result_before,
        "after": result_after,
        "eval_delta": eval_delta,
    }
