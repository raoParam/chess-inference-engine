"""Stockfish client wrapper using python-chess UCI engine interface.

Layer: Layer 1 Helper / Engine Interface
Responsibility: Interfaces with the Stockfish chess engine via chess.engine.SimpleEngine.popen_uci
to retrieve position evaluations, best moves, and principal variations, supporting persistent sessions,
evaluation caching, and fast time-limited evaluation limits.
"""

import gc
import logging
import os
import shutil
import threading
from typing import Dict, Optional, Tuple

import chess
import chess.engine

from backend.config import (
    DEFAULT_MOVE_TIME_LIMIT,
    STOCKFISH_DEPTH,
    STOCKFISH_ELO_CAP,
    STOCKFISH_HASH_MB,
    STOCKFISH_MULTIPV,
    STOCKFISH_PATH,
    STOCKFISH_THREADS,
)
from backend.models import StockfishResult

logger = logging.getLogger(__name__)

MATE_EVAL_MAX: float = 999.0
DEFAULT_TIMEOUT_SECONDS: float = DEFAULT_MOVE_TIME_LIMIT


def _get_stockfish_executable() -> str:
    """Resolves and validates the Stockfish executable path."""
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
        "Please ensure Stockfish is installed and set the STOCKFISH_PATH "
        "environment variable."
    )


class StockfishSession:
    """Manages the lifecycle of a persistent Stockfish engine instance for multi-position analysis.

    Supports context manager usage (with StockfishSession() as session: ...).
    Engine process launch is handled on demand / lazily when position evaluation is required.
    Maintains an evaluation cache to eliminate duplicate FEN calculations under the same settings.
    """

    def __init__(
        self,
        engine_path: Optional[str] = None,
        threads: int = STOCKFISH_THREADS,
        hash_mb: int = STOCKFISH_HASH_MB,
        time_limit: float = DEFAULT_MOVE_TIME_LIMIT,
    ) -> None:
        self.engine_path = engine_path
        self.threads = threads
        self.hash_mb = hash_mb
        self.time_limit = time_limit
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self._cache: Dict[Tuple[str, int, int], StockfishResult] = {}
        self._lock = threading.Lock()

    def start(self) -> "StockfishSession":
        """Starts and configures the persistent Stockfish engine process if not already started."""
        with self._lock:
            if self.engine is None:
                resolved_path = self.engine_path or _get_stockfish_executable()
                logger.info(
                    f"Starting new Stockfish subprocess (path='{resolved_path}', threads={self.threads}, hash_mb={self.hash_mb})"
                )
                try:
                    self.engine = chess.engine.SimpleEngine.popen_uci(
                        resolved_path,
                        timeout=self.time_limit,
                    )
                    config = {
                        "Threads": self.threads,
                        "Hash": self.hash_mb,
                    }
                    if STOCKFISH_ELO_CAP > 0:
                        config["UCI_LimitStrength"] = True
                        config["UCI_Elo"] = max(STOCKFISH_ELO_CAP, 1320)
                    self.engine.configure(config)
                    logger.info("Stockfish subprocess started and configured successfully")
                except Exception as exc:
                    logger.error(f"Failed to start Stockfish subprocess: {exc}")
                    self.close()
                    raise exc
        return self

    def close(self) -> None:
        """Safely terminates and cleans up the persistent Stockfish engine process."""
        self._cache.clear()
        with self._lock:
            if self.engine is not None:
                logger.info("Closing Stockfish subprocess...")
                try:
                    self.engine.quit()
                except Exception as quit_exc:
                    try:
                        self.engine.close()
                    except Exception as close_exc:
                        logger.warning(
                            "Failed to cleanly terminate Stockfish subprocess (quit failed: %s; close failed: %s)",
                            quit_exc,
                            close_exc,
                        )
                finally:
                    self.engine = None
                logger.info("Stockfish subprocess closed successfully")
        gc.collect()

    def __enter__(self) -> "StockfishSession":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def analyze(
        self,
        fen: str,
        depth: int = STOCKFISH_DEPTH,
        multipv: int = STOCKFISH_MULTIPV,
        time_limit: Optional[float] = None,
    ) -> StockfishResult:
        """Runs Stockfish analysis on a given FEN position using this persistent session."""
        try:
            board = chess.Board(fen)
        except Exception as exc:
            raise ValueError(f"Invalid FEN string provided: {exc}") from exc

        cache_key = (board.epd(), depth, multipv)

        # 1. Check session cache
        if cache_key in self._cache:
            return self._cache[cache_key]

        # 2. Handle immediate game-over states without invoking engine
        if board.is_checkmate():
            eval_score = (
                -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
            )
            result = StockfishResult(
                eval=eval_score,
                best_move="",
                pv=[],
                depth=depth,
                mate_in=0,
            )
            self._cache[cache_key] = result
            return result

        if board.is_stalemate() or board.is_insufficient_material():
            result = StockfishResult(
                eval=0.0,
                best_move="",
                pv=[],
                depth=depth,
                mate_in=None,
            )
            self._cache[cache_key] = result
            return result

        # 3. Lazily start the engine if not yet running
        if self.engine is None:
            self.start()

        effective_timeout = (
            time_limit if time_limit is not None else self.time_limit
        )

        try:
            limit = chess.engine.Limit(
                depth=depth,
                time=effective_timeout,
            )

            assert self.engine is not None
            with self._lock:
                info_list = self.engine.analyse(
                    board,
                    limit=limit,
                    multipv=multipv,
                )

            # multipv=1 returns a single dict;
            # multipv>1 returns a list of dicts.
            primary_info = (
                info_list[0]
                if isinstance(info_list, list)
                else info_list
            )

            # Evaluation score from White's perspective
            score_obj = primary_info["score"].white()

            if score_obj.is_mate():
                mate_steps = score_obj.mate()
                mate_in = mate_steps
                dist = min(99, abs(mate_steps)) if mate_steps is not None else 1
                sign = 1.0 if (mate_steps is not None and mate_steps > 0) else -1.0
                eval_val = sign * (MATE_EVAL_MAX - dist)
            else:
                mate_in = None
                cp = score_obj.score()
                eval_val = round(
                    (cp if cp is not None else 0) / 100.0,
                    2,
                )

            # Extract principal variation
            pv_moves = primary_info.get("pv", [])

            pv_uci = [
                move.uci()
                for move in pv_moves
            ]

            # Extract best move in SAN
            if pv_moves:
                try:
                    best_move_san = board.san(pv_moves[0])
                except Exception:
                    best_move_san = pv_moves[0].uci()
            else:
                best_move_san = ""

            # Extract alternative evaluations for multipv > 1 (White's perspective)
            alt_evals: List[float] = []
            if isinstance(info_list, list) and len(info_list) > 1:
                for alt_info in info_list[1:]:
                    if "score" in alt_info:
                        alt_score_obj = alt_info["score"].white()
                        if alt_score_obj.is_mate():
                            alt_m = alt_score_obj.mate()
                            alt_dist = min(99, abs(alt_m)) if alt_m is not None else 1
                            alt_sign = 1.0 if (alt_m is not None and alt_m > 0) else -1.0
                            alt_val = alt_sign * (MATE_EVAL_MAX - alt_dist)
                        else:
                            alt_cp = alt_score_obj.score()
                            alt_val = round((alt_cp if alt_cp is not None else 0) / 100.0, 2)
                        alt_evals.append(alt_val)

            result = StockfishResult(
                eval=eval_val,
                best_move=best_move_san,
                pv=pv_uci,
                depth=primary_info.get("depth", depth),
                mate_in=mate_in,
                alt_evals=alt_evals,
            )
            self._cache[cache_key] = result
            return result

        except TimeoutError as te:
            raise TimeoutError(
                f"Stockfish analysis timed out after {effective_timeout} seconds."
            ) from te

        except chess.engine.EngineTerminatedError as ete:
            self.close()
            raise RuntimeError(
                f"Stockfish engine terminated unexpectedly: {ete}"
            ) from ete

        except chess.engine.EngineError as ee:
            self.close()
            raise RuntimeError(
                f"Stockfish engine error occurred: {ee}"
            ) from ee


def analyze(
    fen: str,
    depth: int = STOCKFISH_DEPTH,
    multipv: int = STOCKFISH_MULTIPV,
    time_limit: float = DEFAULT_MOVE_TIME_LIMIT,
    session: Optional[StockfishSession] = None,
) -> StockfishResult:
    """Runs Stockfish analysis on a given FEN position.

    If an active StockfishSession is provided, reuses its persistent engine instance and cache.
    Otherwise, creates and manages a single-use session.
    """
    if session is not None:
        return session.analyze(
            fen=fen,
            depth=depth,
            multipv=multipv,
            time_limit=time_limit,
        )

    with StockfishSession(time_limit=time_limit) as temp_session:
        return temp_session.analyze(
            fen=fen,
            depth=depth,
            multipv=multipv,
            time_limit=time_limit,
        )
