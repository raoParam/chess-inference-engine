"""Unit tests for position parser.

Layer: Testing
Responsibility: Verifies parse_fen, apply_move, and parse_pgn utilities against standard test positions.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.engine import position_parser


class TestPositionParser(unittest.TestCase):
    """Test suite for position_parser module."""

    def test_parse_valid_fen(self) -> None:
        """Tests parsing a valid FEN string."""
        start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        board = position_parser.parse_fen(start_fen)
        self.assertIsInstance(board, chess.Board)
        self.assertEqual(board.fen(), start_fen)

    def test_parse_invalid_fen_raises(self) -> None:
        """Tests that invalid FEN raises ValueError."""
        with self.assertRaises(ValueError):
            position_parser.parse_fen("invalid_fen_here")

    def test_apply_move_uci_and_san(self) -> None:
        """Tests applying moves via UCI and SAN notation."""
        start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        
        # Test UCI move
        fen_after_e4 = position_parser.apply_move(start_fen, "e2e4")
        self.assertIn("4P3", fen_after_e4)
        self.assertTrue(fen_after_e4.startswith("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq"))

        # Test SAN move from that new position
        fen_after_e5 = position_parser.apply_move(fen_after_e4, "e5")
        self.assertIn("4p3", fen_after_e5)

    def test_apply_illegal_move_raises(self) -> None:
        """Tests that an illegal move raises ValueError."""
        start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        with self.assertRaises(ValueError):
            position_parser.apply_move(start_fen, "e2e5")  # Pawn can't jump 3 squares

    def test_parse_pgn(self) -> None:
        """Tests parsing full PGN text into sequential move objects."""
        pgn_text = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. d3 Nf6"
        moves = position_parser.parse_pgn(pgn_text)

        self.assertEqual(len(moves), 8)

        # Verify first move (1. e4)
        self.assertEqual(moves[0]["move_number"], 1)
        self.assertEqual(moves[0]["color"], "white")
        self.assertEqual(moves[0]["san"], "e4")
        self.assertEqual(moves[0]["uci"], "e2e4")
        self.assertEqual(moves[0]["fen_before"], "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")

        # Verify second move (1... e5)
        self.assertEqual(moves[1]["move_number"], 1)
        self.assertEqual(moves[1]["color"], "black")
        self.assertEqual(moves[1]["san"], "e5")
        self.assertEqual(moves[1]["uci"], "e7e5")
        # Continuity check: fen_before of move 2 == fen_after of move 1
        self.assertEqual(moves[1]["fen_before"], moves[0]["fen_after"])

        # Verify continuity across entire game
        for i in range(1, len(moves)):
            self.assertEqual(
                moves[i]["fen_before"],
                moves[i - 1]["fen_after"],
                f"Discontinuity at move index {i}",
            )


if __name__ == "__main__":
    unittest.main()
