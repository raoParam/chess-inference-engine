"""Unit tests for Stockfish client wrapper.

Layer: Testing
Responsibility: Verifies Stockfish client analyze() and compare() functions,
including error handling for invalid FENs, game-over states, missing binaries, and engine outputs.
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.engine import stockfish_client
from backend.models import StockfishResult


class TestStockfishClient(unittest.TestCase):
    """Test suite for stockfish_client module."""

    def test_invalid_fen_raises_value_error(self) -> None:
        """Verifies that an invalid FEN string raises a ValueError."""
        with self.assertRaises(ValueError):
            stockfish_client.analyze("invalid_fen_string_123")

    def test_checkmate_position_returns_mate_in_zero(self) -> None:
        """Verifies Scholar's mate position returns mate_in=0 without needing engine."""
        # Scholar's mate final position: White checkmated Black (Black turn)
        scholars_mate_fen = "r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4"
        result = stockfish_client.analyze(scholars_mate_fen)
        self.assertEqual(result.mate_in, 0)
        self.assertEqual(result.eval, 999.0)

    def test_stalemate_position_returns_zero_eval(self) -> None:
        """Verifies stalemate position returns 0.0 eval without engine."""
        stalemate_fen = "k7/8/1Q6/8/8/8/8/K7 b - - 0 1"
        result = stockfish_client.analyze(stalemate_fen)
        self.assertEqual(result.eval, 0.0)
        self.assertIsNone(result.mate_in)

    def test_missing_binary_raises_file_not_found(self) -> None:
        """Verifies that a non-existent binary path raises FileNotFoundError."""
        with patch.object(stockfish_client, "STOCKFISH_PATH", "non_existent_binary_xyz.exe"):
            with patch("shutil.which", return_value=None):
                with self.assertRaises(FileNotFoundError):
                    stockfish_client.analyze("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")

    def test_analyze_with_mocked_engine(self) -> None:
        """Verifies analyze() extracts evaluation, best move SAN, and PV correctly."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 45  # +0.45 pawns

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3"), chess.Move.from_uci("b8c6")],
            "depth": 20,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]
        mock_engine.__enter__.return_value = mock_engine
        mock_engine.__exit__.return_value = None

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
                result = stockfish_client.analyze(start_fen, depth=20, multipv=3)

                self.assertIsInstance(result, StockfishResult)
                self.assertEqual(result.eval, 0.45)
                self.assertEqual(result.best_move, "Nf3")
                self.assertEqual(result.pv, ["g1f3", "b8c6"])
                self.assertEqual(result.depth, 20)
                self.assertIsNone(result.mate_in)

    def test_compare_with_mocked_engine(self) -> None:
        """Verifies compare() computes eval_delta accurately."""
        mock_res_before = StockfishResult(eval=0.8, best_move="Nf3", pv=["g1f3"], depth=20)
        mock_res_after = StockfishResult(eval=-3.5, best_move="Nxh5", pv=["f6h5"], depth=20)

        with patch.object(stockfish_client, "analyze", side_effect=[mock_res_before, mock_res_after]):
            comp = stockfish_client.compare("fen_before_mock", "fen_after_mock")
            self.assertEqual(comp["before"], mock_res_before)
            self.assertEqual(comp["after"], mock_res_after)
            self.assertEqual(comp["eval_delta"], -4.3)


if __name__ == "__main__":
    unittest.main()
