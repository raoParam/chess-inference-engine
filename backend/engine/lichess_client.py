"""Lichess Cloud Evaluation Client.

Layer: Layer 1 — Facts & Engine Computation
Responsibility: Queries the free Lichess cloud evaluation API (Stockfish evaluations
stored in Lichess's opening/database cache) as a fast sub-100ms evaluation shortcut.
"""

import json
import logging
import threading
import time
from typing import Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request

import chess

from backend.models import StockfishResult

logger = logging.getLogger(__name__)

# Module-level state
_lock = threading.Lock()
_cooldown_until: float = 0.0
_cache: Dict[str, Optional[StockfishResult]] = {}
_CACHE_MAX_ENTRIES: int = 5000


def _get_epd(fen: str) -> str:
    """Extracts EPD representation (first 4 FEN fields: piece placement, active color, castling, en-passant)."""
    parts = fen.strip().split()
    return " ".join(parts[:4]) if len(parts) >= 4 else fen.strip()


def get_cloud_eval(fen: str) -> Optional[StockfishResult]:
    """Queries Lichess cloud evaluation API for pre-computed Stockfish analysis.

    Returns:
        StockfishResult if available in Lichess cache, or None if unavailable/error.
    """
    if not fen:
        return None

    epd = _get_epd(fen)

    global _cooldown_until

    with _lock:
        # Check in-memory cache first (including cached 404 None results)
        if epd in _cache:
            return _cache[epd]

        # Check rate-limit cooldown
        if time.time() < _cooldown_until:
            return None

        try:
            params = urllib.parse.urlencode({"fen": fen.strip(), "multiPv": 1})
            url = f"https://lichess.org/api/cloud-eval?{params}"
            req = urllib.request.Request(
                url,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "movewise/1.0",
                },
                method="GET",
            )

            with urllib.request.urlopen(req, timeout=3.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))

            pvs = data.get("pvs", [])
            if not pvs:
                return None

            pv0 = pvs[0]
            moves_str = pv0.get("moves", "").strip()
            pv_list = moves_str.split() if moves_str else []

            # Both cp and mate are from White's perspective
            if "mate" in pv0 and pv0["mate"] is not None:
                mate_in = int(pv0["mate"])
                dist = min(99, abs(mate_in))
                eval_val = (999.0 - dist) if mate_in > 0 else -(999.0 - dist)
            else:
                cp = pv0.get("cp", 0)
                eval_val = round(float(cp) / 100.0, 2)
                mate_in = None

            best_move_san = ""
            if pv_list:
                first_uci = pv_list[0]
                try:
                    board = chess.Board(fen)
                    best_move_san = board.san(chess.Move.from_uci(first_uci))
                except Exception:
                    best_move_san = first_uci

            depth = int(data.get("depth", 0))

            result = StockfishResult(
                eval=eval_val,
                best_move=best_move_san,
                pv=pv_list,
                depth=depth,
                mate_in=mate_in,
            )

            if len(_cache) >= _CACHE_MAX_ENTRIES:
                _cache.clear()
            _cache[epd] = result
            return result

        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                # 404 Not Found: Cache negative result
                if len(_cache) >= _CACHE_MAX_ENTRIES:
                    _cache.clear()
                _cache[epd] = None
                return None
            elif exc.code == 429:
                _cooldown_until = time.time() + 60.0
                return None
            else:
                logger.warning("Lichess cloud-eval HTTP error: %s", exc)
                return None
        except Exception as exc:
            logger.warning("Lichess cloud-eval error: %s", exc)
            return None


def pv_to_san(fen: str, pv_uci: List[str], max_moves: int = 10) -> str:
    """Converts a sequence of UCI moves to formatted SAN string using chess.Board.variation_san.

    Validates move legality sequentially; stops if an illegal move is encountered.
    Returns empty string on failure.
    """
    try:
        board = chess.Board(fen)
        legal_moves: List[chess.Move] = []
        for uci_str in pv_uci[:max_moves]:
            try:
                move = chess.Move.from_uci(uci_str)
            except Exception:
                break
            if move in board.legal_moves:
                legal_moves.append(move)
                board.push(move)
            else:
                break

        if not legal_moves:
            return ""

        # Re-initialize to starting position to format the SAN sequence
        start_board = chess.Board(fen)
        return start_board.variation_san(legal_moves)
    except Exception:
        return ""
