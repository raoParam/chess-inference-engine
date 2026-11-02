"""Unit and integration tests for Opening Book Fast Path.

Layer: Testing
Responsibility: Tests opening book loader, canonical position key invariances,
lookup behavior, fail-safe error handling, and pipeline fast-path engine call skipping.
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

import chess
from fastapi.testclient import TestClient

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api.main import app
from backend.engine.opening_book import (
    OpeningBookEntry,
    get_canonical_position_key,
    is_book_move,
    load_opening_book,
    lookup_opening,
)


class TestOpeningBook(unittest.TestCase):
    """Test suite for Opening Book Fast Path module."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_starting_position_lookup(self) -> None:
        """Tests that the starting position is identified with standard first moves."""
        start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        entry = lookup_opening(start_fen)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.name, "Starting Position")
        self.assertIn("e4", entry.moves)
        self.assertIn("d4", entry.moves)

    def test_known_italian_game_lookup(self) -> None:
        """Tests lookup for Italian Game position (1. e4 e5 2. Nf3 Nc6 3. Bc4)."""
        board = chess.Board()
        for m in ["e4", "e5", "Nf3", "Nc6", "Bc4"]:
            board.push_san(m)

        entry = lookup_opening(board)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.name, "Italian Game")
        self.assertEqual(entry.eco, "C50")
        self.assertIn("Bc5", entry.moves)

    def test_known_sicilian_lookup(self) -> None:
        """Tests lookup for Sicilian Defense (1. e4 c5)."""
        board = chess.Board()
        board.push_san("e4")
        board.push_san("c5")

        entry = lookup_opening(board)
        self.assertIsNotNone(entry)
        self.assertEqual(entry.name, "Sicilian Defense")
        self.assertEqual(entry.eco, "B20")
        self.assertIn("Nf3", entry.moves)

    def test_unknown_position_returns_none(self) -> None:
        """Tests that a non-book / middlegame position returns None."""
        unknown_fen = "r1bqk2r/pp2ppbp/2pp1np1/8/3PP3/2N1BP2/PPPQ2PP/R3KBNR w KQkq - 0 7"
        # Alter pieces arbitrarily to guarantee unknown state
        b = chess.Board()
        b.set_fen("8/8/8/4k3/4K3/8/8/8 w - - 0 50")
        entry = lookup_opening(b)
        self.assertIsNone(entry)

    def test_different_move_counters_produce_identical_key(self) -> None:
        """Verifies canonical key ignores halfmove clock and fullmove number."""
        fen_move1 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
        fen_move5 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 8 5"

        key1 = get_canonical_position_key(fen_move1)
        key2 = get_canonical_position_key(fen_move5)
        self.assertEqual(key1, key2)
        self.assertEqual(key1, "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -")

    def test_castling_rights_affect_canonical_key(self) -> None:
        """Verifies lost castling rights change the canonical position key."""
        fen_with_castling = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        fen_no_castling = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w - - 0 2"

        key1 = get_canonical_position_key(fen_with_castling)
        key2 = get_canonical_position_key(fen_no_castling)
        self.assertNotEqual(key1, key2)

    def test_side_to_move_affects_canonical_key(self) -> None:
        """Verifies active color changes the canonical position key."""
        fen_white = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        fen_black = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1"

        key1 = get_canonical_position_key(fen_white)
        key2 = get_canonical_position_key(fen_black)
        self.assertNotEqual(key1, key2)

    def test_book_loads_only_once_in_memory(self) -> None:
        """Verifies the book loader caches results and returns the same dictionary instance."""
        book1 = load_opening_book()
        book2 = load_opening_book()
        self.assertIs(book1, book2)

    def test_malformed_or_missing_book_fails_safely(self) -> None:
        """Verifies loader returns empty dict without crashing if file is missing."""
        missing_path = "non_existent_directory/missing_book.json"
        book = load_opening_book(json_path=missing_path, force_reload=True)
        self.assertEqual(book, {})

        # Restore cache
        load_opening_book(force_reload=True)

    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_known_opening_skips_stockfish_evaluation(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock
    ) -> None:
        """Verifies a 4-ply opening game (1. e4 e5 2. Nf3 Nc6) skips Stockfish for book positions."""
        mock_engine = MagicMock()
        mock_popen.return_value = mock_engine

        pgn_text = "1. e4 e5 2. Nf3 Nc6 *"  # 4 plies = 5 positions (P0..P4 all in opening book)
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(len(data["moves"]), 4)

        # All 4 moves should be marked as book moves
        for move in data["moves"]:
            self.assertTrue(move["opening_book_hit"])
            self.assertEqual(move["classification"], "BOOK")
            self.assertIn("Theoretical book move", move["explanation"])

        # Stockfish should NOT be called for any of the 5 book positions!
        self.assertEqual(mock_engine.analyse.call_count, 0)

    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_game_leaving_book_resumes_stage_1_normally(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock
    ) -> None:
        """Verifies that once a move leaves the book, Stockfish is called for subsequent positions."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 15

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }
        mock_engine = MagicMock()
        mock_engine.analyse.return_value = mock_info
        mock_popen.return_value = mock_engine

        # 1. e4 e5 2. a3 (2. a3 is non-book)
        pgn_text = "1. e4 e5 2. a3 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        moves = data["moves"]
        self.assertEqual(len(moves), 3)

        # Move 1 (e4): Book
        self.assertTrue(moves[0]["opening_book_hit"])
        self.assertEqual(moves[0]["classification"], "BOOK")

        # Move 2 (e5): Book
        self.assertTrue(moves[1]["opening_book_hit"])
        self.assertEqual(moves[1]["classification"], "BOOK")

        # Move 3 (a3): Not book -> Evaluated by Stage 1 Stockfish
        self.assertFalse(moves[2]["opening_book_hit"])
        self.assertIn(moves[2]["classification"], ["BRILLIANT", "GREAT", "BEST", "EXCELLENT", "GOOD", "INACCURACY", "MISS", "MISTAKE", "BLUNDER"])

        # Stockfish should be called ONLY for the position after 2. a3 (1 call total)
        self.assertEqual(mock_engine.analyse.call_count, 1)


if __name__ == "__main__":
    unittest.main()
