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
_LICHESS_TRIE_CACHE: Optional[Dict] = None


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


def load_lichess_opening_trie(json_path: Optional[str] = None, force_reload: bool = False) -> Dict:
    global _LICHESS_TRIE_CACHE
    if _LICHESS_TRIE_CACHE is not None and not force_reload:
        return _LICHESS_TRIE_CACHE
    if json_path is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        json_path = os.path.join(base_dir, "data", "lichess_openings_trie.json")
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            _LICHESS_TRIE_CACHE = json.load(f)
    except Exception:
        _LICHESS_TRIE_CACHE = {}
    return _LICHESS_TRIE_CACHE


def lookup_opening_sequence(uci_moves: List[str]) -> Optional[OpeningBookEntry]:
    """Returns the longest recognized opening entry for an exact UCI move prefix."""
    trie = load_lichess_opening_trie()
    node = trie
    longest: Optional[OpeningBookEntry] = None
    for uci in uci_moves:
        children = node.get("n", {}) if isinstance(node, dict) else {}
        node = children.get(uci)
        if node is None:
            break
        if node.get("e") or node.get("o"):
            longest = OpeningBookEntry(
                name=node.get("o") or "Unknown Opening",
                eco=node.get("e"),
                moves=[],
            )
    return longest


def is_book_move_sequence(uci_moves: List[str], next_move_uci: str) -> bool:
    """Recognizes a played move only while the full sequence remains in theory."""
    trie = load_lichess_opening_trie()
    node = trie
    for uci in uci_moves:
        children = node.get("n", {}) if isinstance(node, dict) else {}
        node = children.get(uci)
        if node is None:
            return False
    children = node.get("n", {}) if isinstance(node, dict) else {}
    return next_move_uci in children


@dataclass
class MoveOpeningClassification:
    """Classification result for a single move within a game sequence."""
    is_book: bool
    opening_name: Optional[str] = None
    eco: Optional[str] = None
    book_continuations: List[str] = field(default_factory=list)


def classify_game_opening_sequence(uci_moves: List[str]) -> List[MoveOpeningClassification]:
    """Replays a game move-by-move from the starting position through the Lichess opening trie.

    - Every move that continues a recognized theoretical opening line receives is_book = True.
    - Once the game plays a move not in the trie's continuation set, the game has deviated.
    - After deviation, ALL subsequent moves receive is_book = False.
    """
    trie = load_lichess_opening_trie()
    results: List[MoveOpeningClassification] = []

    current_node = trie
    deviated = False
    last_eco: Optional[str] = None
    last_name: Optional[str] = None

    for uci in uci_moves:
        if deviated or not isinstance(current_node, dict):
            results.append(
                MoveOpeningClassification(
                    is_book=False,
                    opening_name=last_name,
                    eco=last_eco,
                    book_continuations=[],
                )
            )
            continue

        children = current_node.get("n", {}) if isinstance(current_node, dict) else {}
        if uci in children:
            next_node = children[uci]
            eco = next_node.get("e") or last_eco
            name = next_node.get("o") or last_name
            if eco:
                last_eco = eco
            if name:
                last_name = name

            next_children = list(next_node.get("n", {}).keys()) if isinstance(next_node, dict) else []

            results.append(
                MoveOpeningClassification(
                    is_book=True,
                    opening_name=last_name or name or "Theoretical Opening Move",
                    eco=last_eco or eco,
                    book_continuations=next_children,
                )
            )
            current_node = next_node
        else:
            deviated = True
            results.append(
                MoveOpeningClassification(
                    is_book=False,
                    opening_name=last_name,
                    eco=last_eco,
                    book_continuations=list(children.keys()),
                )
            )
            current_node = None

    return results

