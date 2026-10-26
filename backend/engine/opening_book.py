"""Opening Book Fast Path Module.

Layer: Layer 1 / Engine Helper
Responsibility: Provides an in-memory canonical opening book lookup to bypass unnecessary
Stockfish analysis for standard theoretical opening positions.

Canonical Position Key:
Uses `board.epd()` (Extended Position Description, 4 fields):
  1. Piece placement
  2. Active color ('w' or 'b')
  3. Castling availability ('KQkq', '-', etc.)
  4. En passant target square ('e3', '-', etc.)
This key is invariant to halfmove clock and fullmove number counters.
"""

from dataclasses import dataclass, field
import json
import logging
import os
from typing import Dict, List, Optional, Union

import chess

logger = logging.getLogger(__name__)


@dataclass
class OpeningBookEntry:
    """Represents a theoretical opening entry in the opening book."""
    name: str
    eco: Optional[str] = None
    moves: List[str] = field(default_factory=list)


# In-memory singleton opening book cache
_OPENING_BOOK_CACHE: Optional[Dict[str, OpeningBookEntry]] = None


def get_canonical_position_key(board_or_fen: Union[chess.Board, str]) -> str:
    """Returns the canonical position key (EPD) for a board or FEN string.

    Captures piece layout, turn, castling rights, and en-passant square,
    while ignoring halfmove clock and fullmove number.
    """
    if isinstance(board_or_fen, chess.Board):
        return board_or_fen.epd()
    try:
        b = chess.Board(board_or_fen)
        return b.epd()
    except Exception as exc:
        # Fallback to normalized FEN split if parsing fails
        parts = board_or_fen.strip().split()
        if len(parts) >= 4:
            fallback_key = " ".join(parts[:4])
        else:
            fallback_key = board_or_fen.strip()
        logger.warning(
            "Failed to parse FEN '%s' (%s); falling back to naive key '%s'",
            board_or_fen,
            exc,
            fallback_key,
        )
        return fallback_key


def load_opening_book(json_path: Optional[str] = None, force_reload: bool = False) -> Dict[str, OpeningBookEntry]:
    """Loads and caches the local opening book JSON into memory.

    Fails safely and returns an empty dictionary if the file is missing or malformed.
    """
    global _OPENING_BOOK_CACHE
    if _OPENING_BOOK_CACHE is not None and not force_reload:
        return _OPENING_BOOK_CACHE

    if json_path is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        json_path = os.path.join(base_dir, "data", "opening_book.json")

    book: Dict[str, OpeningBookEntry] = {}
    if not os.path.exists(json_path):
        logger.error("Opening book JSON file not found at: %s", json_path)
        _OPENING_BOOK_CACHE = book
        return book

    try:
        with open(json_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
            if isinstance(raw_data, dict):
                for key, val in raw_data.items():
                    if isinstance(val, dict) and "name" in val:
                        book[key] = OpeningBookEntry(
                            name=val.get("name", "Unknown Opening"),
                            eco=val.get("eco"),
                            moves=val.get("moves", []),
                        )
    except Exception as exc:
        # Fail safely on any JSON or OS error
        logger.error("Failed to load opening book from '%s': %s", json_path, exc, exc_info=True)
        book = {}

    _OPENING_BOOK_CACHE = book
    return book


def lookup_opening(board_or_fen: Union[chess.Board, str]) -> Optional[OpeningBookEntry]:
    """Looks up a board or FEN position in the opening book."""
    book = load_opening_book()
    key = get_canonical_position_key(board_or_fen)
    return book.get(key)


def is_book_move(board_or_fen: Union[chess.Board, str], move_san_or_uci: str) -> bool:
    """Checks whether a specific move is a known theoretical continuation from the position."""
    entry = lookup_opening(board_or_fen)
    if not entry or not entry.moves:
        return False

    move_clean = move_san_or_uci.strip()
    return move_clean in entry.moves
