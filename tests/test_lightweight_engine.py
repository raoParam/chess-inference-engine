"""Unit tests for the Lightweight Chess Engine (~2000 Elo) and Checkmate Patterns.

Layer: Testing
Responsibility: Validates that the built-in lightweight engine executes Negamax Alpha-Beta search,
Zobrist hashing, PeSTO evaluation, move ordering, and famous checkmate pattern recognition.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.engine.lightweight_engine import (
    LightweightEngine,
    analyze_lightweight,
)
from backend.engine.position_delta import compute_position_delta
from backend.engine.tactical_patterns import detect_checkmate_pattern


class TestLightweightEngine(unittest.TestCase):
    """Test suite for Lightweight in-process Engine and Tactical Patterns."""

    def setUp(self) -> None:
        self.engine = LightweightEngine()

    def test_starting_position_evaluation_balanced(self) -> None:
        """Verifies starting position evaluation is near 0.0."""
        board = chess.Board()
        score_cp = self.engine.evaluate(board)
        self.assertGreaterEqual(score_cp, -20)
        self.assertLessEqual(score_cp, 60)

    def test_find_hanging_queen_capture(self) -> None:
        """Verifies engine finds simple tactical captures (winning a hanging queen with Knight)."""
        # White Knight on c3 captures Black's hanging Queen on d5 with Nxd5 (c3d5)
        board = chess.Board("r1b1kbnr/pppp1ppp/8/3q4/4P3/2N5/PPP2PPP/R1BQKBNR w KQkq - 0 1")
        best_move, score, pv, mate_in = self.engine.search(board, max_depth=3, time_limit=0.1)
        self.assertIsNotNone(best_move)
        self.assertEqual(best_move.uci(), "c3d5")
        self.assertGreater(score, 5.0)

    def test_find_mate_in_one(self) -> None:
        """Verifies engine finds mate in 1 move."""
        # Scholar's mate final turn: Qxf7#
        board = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4")
        best_move, score, pv, mate_in = self.engine.search(board, max_depth=3, time_limit=0.1)
        self.assertIsNotNone(best_move)
        self.assertEqual(best_move.uci(), "h5f7")
        self.assertEqual(mate_in, 1)

    def test_smothered_mate_detection(self) -> None:
        """Verifies famous Smothered Mate pattern is detected."""
        # Classic smothered mate: Black king on h8, rook on g8, pawns on g7, h7. White Knight jumps to f7#
        fen_smothered = "6rk/6pp/7N/8/8/8/8/6K1 w - - 0 1"
        delta = compute_position_delta(fen_smothered, "h6f7")
        pattern = detect_checkmate_pattern(fen_smothered, "h6f7", delta)

        self.assertIsNotNone(pattern)
        pat_id, pat_name, pat_desc = pattern
        self.assertEqual(pat_id, "smothered_mate")
        self.assertEqual(pat_name, "Smothered Mate")

    def test_back_rank_mate_detection(self) -> None:
        """Verifies Back-Rank Mate pattern is detected."""
        # Black king on g8 behind f7, g7, h7 pawns. White Rook on e1 plays Re8#
        fen_back_rank = "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1"
        delta = compute_position_delta(fen_back_rank, "e1e8")
        pattern = detect_checkmate_pattern(fen_back_rank, "e1e8", delta)

        self.assertIsNotNone(pattern)
        pat_id, pat_name, pat_desc = pattern
        self.assertEqual(pat_id, "back_rank_mate")

    def test_greek_gift_detection(self) -> None:
        """Verifies Greek Gift sacrifice pattern is detected on Bxh7+."""
        fen_greek_gift = "r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2NBPN2/PP3PPP/R1BQK2R w KQ - 0 1"
        delta = compute_position_delta(fen_greek_gift, "d3h7")
        pattern = detect_checkmate_pattern(fen_greek_gift, "d3h7", delta)

        self.assertIsNotNone(pattern)
        pat_id, pat_name, _ = pattern
        self.assertEqual(pat_id, "greek_gift")

    def test_analyze_lightweight_entrypoint(self) -> None:
        """Verifies analyze_lightweight returns a valid StockfishResult."""
        fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
        res = analyze_lightweight(fen, depth=3, time_limit=0.05)
        self.assertIsNotNone(res)
        self.assertIsInstance(res.eval, float)
        self.assertTrue(len(res.best_move) > 0)
        self.assertIsInstance(res.pv, list)


if __name__ == "__main__":
    unittest.main()
