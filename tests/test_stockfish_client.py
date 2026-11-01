"""Unit tests for Stockfish client wrapper and session management.

Layer: Testing
Responsibility: Verifies Stockfish client analyze() and StockfishSession persistent
lifecycle, including process reuse, cleanup on success, cleanup on exception, and error handling.
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.engine import stockfish_client
from backend.engine.stockfish_client import StockfishSession
from backend.models import StockfishResult


class TestStockfishClient(unittest.TestCase):
    """Test suite for stockfish_client module and StockfishSession."""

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

    def test_session_reuses_single_engine_process_for_multiple_positions(self) -> None:
        """Verifies StockfishSession reuses exactly one engine process across multiple evaluations."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 20

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("e2e4")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine) as mock_popen:
                with StockfishSession() as session:
                    fen1 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
                    fen2 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
                    fen3 = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"

                    res1 = session.analyze(fen1)
                    res2 = session.analyze(fen2)
                    res3 = session.analyze(fen3)

                    self.assertEqual(res1.eval, 0.2)
                    self.assertEqual(res2.eval, 0.2)
                    self.assertEqual(res3.eval, 0.2)

                # Verify popen_uci was called exactly ONCE across all 3 evaluations
                self.assertEqual(mock_popen.call_count, 1)
                # Verify analyse was called 3 times on that single instance
                self.assertEqual(mock_engine.analyse.call_count, 3)
                # Verify quit was called upon session close
                mock_engine.quit.assert_called_once()

    def test_session_cleans_up_engine_on_exception(self) -> None:
        """Verifies StockfishSession closes the engine process when an exception occurs."""
        mock_engine = MagicMock()

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                session_ref = None
                with self.assertRaises(RuntimeError):
                    with StockfishSession() as session:
                        session_ref = session
                        session.start()
                        raise RuntimeError("Simulated mid-pipeline pipeline crash")

                self.assertIsNotNone(session_ref)
                self.assertIsNone(session_ref.engine)
                mock_engine.quit.assert_called_once()

    def test_session_cache_deduplicates_repeated_fen_evaluations(self) -> None:
        """Verifies StockfishSession caches results for identical (FEN, depth, multipv) requests."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 50

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                with StockfishSession() as session:
                    start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

                    res1 = session.analyze(start_fen, depth=15)
                    res2 = session.analyze(start_fen, depth=15)  # exact same FEN + depth

                    self.assertEqual(res1.eval, 0.5)
                    self.assertEqual(res2.eval, 0.5)
                    # analyse should only have been called ONCE due to session cache
                    self.assertEqual(mock_engine.analyse.call_count, 1)

    def test_session_cache_distinguishes_different_analysis_depths(self) -> None:
        """Verifies StockfishSession cache key includes depth and recalculates when depth differs."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 50

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                with StockfishSession() as session:
                    start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

                    session.analyze(start_fen, depth=15)
                    session.analyze(start_fen, depth=20)  # different depth

                    # analyse should have been called TWICE (once for depth 15, once for depth 20)
                    self.assertEqual(mock_engine.analyse.call_count, 2)

    def test_session_cache_distinguishes_different_multipv_settings(self) -> None:
        """Verifies StockfishSession cache key includes multipv and does not mix MultiPV=1 with MultiPV=3."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 50

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                with StockfishSession() as session:
                    start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

                    session.analyze(start_fen, depth=15, multipv=1)
                    session.analyze(start_fen, depth=15, multipv=3)  # different multipv

                    # analyse should have been called TWICE (once for multipv 1, once for multipv 3)
                    self.assertEqual(mock_engine.analyse.call_count, 2)

    def test_session_analyze_handles_single_infodict_return(self) -> None:
        """Verifies StockfishSession correctly handles a single InfoDict return from engine.analyse when multipv=1."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 45

        # Return single dict rather than list
        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("e2e4")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = mock_info  # not a list

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                with StockfishSession() as session:
                    start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
                    result = session.analyze(start_fen, depth=15, multipv=1)

                    self.assertEqual(result.eval, 0.45)
                    self.assertEqual(result.pv, ["e2e4"])
                    self.assertEqual(result.best_move, "e4")
                    self.assertEqual(result.depth, 15)
                    self.assertIsNone(result.mate_in)

    def test_session_analyze_handles_engine_forced_mate_with_multipv_1(self) -> None:
        """Verifies StockfishSession correctly detects forced mate with multipv=1."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = True
        mock_score.mate.return_value = 2  # Mate in 2 for White

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("f3f7")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = mock_info
        mock_popen = MagicMock(return_value=mock_engine)

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", mock_popen):
                with StockfishSession() as session:
                    fen = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 1"
                    result = session.analyze(fen, depth=15, multipv=1)

                    self.assertEqual(result.eval, 999.0)
                    self.assertEqual(result.mate_in, 2)
                    self.assertEqual(result.best_move, "Qxf7#")
                    self.assertEqual(result.pv, ["f3f7"])

    def test_analyze_default_time_limit_matches_config(self) -> None:
        """Verifies analyze() and StockfishSession default time_limit matches DEFAULT_MOVE_TIME_LIMIT from config."""
        import inspect
        from backend.config import DEFAULT_MOVE_TIME_LIMIT

        sig_analyze = inspect.signature(stockfish_client.analyze)
        self.assertEqual(sig_analyze.parameters["time_limit"].default, DEFAULT_MOVE_TIME_LIMIT)

        sig_session = inspect.signature(StockfishSession.__init__)
        self.assertEqual(sig_session.parameters["time_limit"].default, DEFAULT_MOVE_TIME_LIMIT)

    def test_session_configure_call(self) -> None:
        """Verifies StockfishSession configures Threads and Hash, and UCI_Elo when capped."""
        mock_engine = MagicMock()
        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=MagicMock(is_mate=lambda: False, score=lambda: 10))),
            "pv": [chess.Move.from_uci("e2e4")],
            "depth": 15,
        }
        mock_engine.analyse.return_value = [mock_info]

        with patch.object(stockfish_client, "_get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=mock_engine):
                # When STOCKFISH_ELO_CAP is 0 (uncapped)
                with patch.object(stockfish_client, "STOCKFISH_ELO_CAP", 0):
                    with StockfishSession() as session:
                        session.start()
                        mock_engine.configure.assert_called_with({
                            "Threads": stockfish_client.STOCKFISH_THREADS,
                            "Hash": stockfish_client.STOCKFISH_HASH_MB,
                        })

                # When STOCKFISH_ELO_CAP is set (e.g. 2400)
                mock_engine.reset_mock()
                with patch.object(stockfish_client, "STOCKFISH_ELO_CAP", 2400):
                    with StockfishSession() as session:
                        session.start()
                        mock_engine.configure.assert_called_with({
                            "Threads": stockfish_client.STOCKFISH_THREADS,
                            "Hash": stockfish_client.STOCKFISH_HASH_MB,
                            "UCI_LimitStrength": True,
                            "UCI_Elo": 2400,
                        })

                # When STOCKFISH_ELO_CAP is below 1320, clamped to 1320
                mock_engine.reset_mock()
                with patch.object(stockfish_client, "STOCKFISH_ELO_CAP", 1000):
                    with StockfishSession() as session:
                        session.start()
                        mock_engine.configure.assert_called_with({
                            "Threads": stockfish_client.STOCKFISH_THREADS,
                            "Hash": stockfish_client.STOCKFISH_HASH_MB,
                            "UCI_LimitStrength": True,
                            "UCI_Elo": 1320,
                        })


if __name__ == "__main__":
    unittest.main()
