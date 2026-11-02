"""Integration and unit tests for FastAPI analysis endpoints.

Layer: Testing
Responsibility: Validates POST /analyze/move and POST /analyze/game endpoints,
pipeline integration across Layers 1-4, FEN deduplication, and HTTP error responses.
"""

import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.api.main import app
from backend.config import DEEP_ANALYSIS_DEPTH, SCREENING_DEPTH
from backend.models import StockfishResult
from backend.api.routes.analyze import _EXPLAIN_CACHE, _EXPLAIN_RATE_LIMIT


class TestAPIEndpoints(unittest.TestCase):
    """Test suite for API endpoints."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        _EXPLAIN_CACHE.clear()
        _EXPLAIN_RATE_LIMIT.clear()
        patcher = patch("backend.api.routes.analyze.get_cloud_eval", return_value=None)
        self.mock_default_cloud_eval = patcher.start()
        self.addCleanup(patcher.stop)

    @patch("backend.api.routes.analyze.analyze")
    def test_post_analyze_move_qh5_blunder(self, mock_analyze: MagicMock) -> None:
        """Tests POST /analyze/move correctly classifies Qh5 as a BLUNDER."""
        # 1. e4 e5 (Black has Nf6 on f6), White plays Qh5
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"

        def mock_engine_analyze(fen: str, depth: int = 20, session=None) -> StockfishResult:
            if fen != fen_before:
                return StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=depth)
            return StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=depth)

        mock_analyze.side_effect = mock_engine_analyze

        payload = {
            "fen_before": fen_before,
            "move": "Qh5",
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["classification"], "BLUNDER")
        concept_ids = [c["concept_id"] for c in data["concepts_matched"]]
        self.assertIn("hanging_piece", concept_ids)
        self.assertTrue(len(data["explanation"]) > 0)
        self.assertTrue(len(data["lesson"]) > 0)
        self.assertGreaterEqual(len(data["reasoning_chain"]), 5)
        self.assertEqual(data["explanation_source"], "template")

    def test_post_analyze_move_invalid_fen(self) -> None:
        """Tests that invalid FEN returns 400 Bad Request."""
        payload = {
            "fen_before": "invalid_fen_string_12345",
            "move": "e4",
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid FEN", response.json()["detail"])

    def test_post_analyze_move_illegal_move(self) -> None:
        """Tests that illegal move returns 400 Bad Request."""
        payload = {
            "fen_before": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "move": "e8e1",  # King cannot jump to e1 from starting position
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Illegal or invalid move", response.json()["detail"])

    @patch("backend.api.routes.analyze.analyze")
    def test_post_analyze_game_pgn(self, mock_analyze: MagicMock) -> None:
        """Tests POST /analyze/game parses PGN and returns full review and summary."""
        mock_analyze.return_value = StockfishResult(
            eval=+0.2, best_move="Nf3", pv=["Nf3"], depth=15
        )

        pgn_text = '[Event "Casual Game"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *'

        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertIn("game_id", data)
        self.assertEqual(len(data["moves"]), 6)  # 1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5
        self.assertIn("summary", data)
        self.assertIn("total_blunders", data["summary"])
        self.assertIn("key_moments", data["summary"])

    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_post_analyze_game_creates_single_engine_process_and_deduplicates(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock, mock_lookup: MagicMock
    ) -> None:
        """Verifies that an entire game analysis request uses 1 process and evaluates each unique position once."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 15

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]
        mock_popen.return_value = mock_engine

        pgn_text = '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *'  # 6 plies -> 7 unique positions
        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        # 1 process launch for the whole request
        self.assertEqual(mock_popen.call_count, 1)
        # 6 plies + 1 = 7 unique position evaluations instead of 12
        self.assertEqual(mock_engine.analyse.call_count, 7)
        # Process cleanly terminated
        mock_engine.quit.assert_called_once()

    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_2_ply_game_evaluates_3_unique_positions(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock, mock_lookup: MagicMock
    ) -> None:
        """Verifies a 2-ply game has 3 unique positions (P0, P1, P2) and evaluates 3 times, not 4."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 10

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]
        mock_popen.return_value = mock_engine

        pgn_text = "1. e4 e5 *"  # 2 plies: start, after e4, after e5 = 3 positions
        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(len(data["moves"]), 2)
        # Verify 3 evaluations (P0, P1, P2), not 4
        self.assertEqual(mock_engine.analyse.call_count, 3)

        # Verify continuity: Move 1 eval_before is exactly Move 0 eval_after
        move0 = data["moves"][0]
        move1 = data["moves"][1]
        self.assertEqual(move0["eval_after"], move1["eval_before"])

    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_non_consecutive_repetition_reuses_cached_fen(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock, mock_lookup: MagicMock
    ) -> None:
        """Verifies non-consecutive repeated FENs (e.g. Knights moving back) are reused without re-evaluating."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 0

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": 15,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [mock_info]
        mock_popen.return_value = mock_engine

        # 4 plies: 1. Nf3 Nf6 2. Ng1 Ng8 (P4 is identical to P0 starting FEN)
        pgn_text = "1. Nf3 Nf6 2. Ng1 Ng8 *"
        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        # Total 5 position steps: P0, P1, P2, P3, P4
        # Since P4 == P0, unique FENs = 4.
        # Should execute exactly 4 analyse() calls, NOT 5 and NOT 8!
        self.assertEqual(mock_engine.analyse.call_count, 4)

    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_post_analyze_game_uses_screening_multipv_1_and_depth_15(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock, mock_lookup: MagicMock
    ) -> None:
        """Verifies POST /analyze/game explicitly requests multipv=1 and SCREENING_DEPTH for position screening."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 10

        # Test with single dict return from engine.analyse (standard python-chess multipv=1 return)
        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": SCREENING_DEPTH,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = mock_info  # single dict return
        mock_popen.return_value = mock_engine

        pgn_text = "1. e4 e5 *"
        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        # Verify all initial screening analyse calls used multipv=1 and SCREENING_DEPTH
        first_call_args = mock_engine.analyse.call_args_list[0]
        _, first_kwargs = first_call_args
        self.assertEqual(first_kwargs.get("multipv"), 1)
        self.assertEqual(first_kwargs["limit"].depth, SCREENING_DEPTH)

    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_two_stage_good_moves_stay_stage_1(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock, mock_lookup: MagicMock
    ) -> None:
        """Verifies normal/good moves are analyzed cheaply in Stage 1 only."""
        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 10

        mock_info = {
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": SCREENING_DEPTH,
        }

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = mock_info
        mock_popen.return_value = mock_engine

        pgn_text = "1. e4 e5 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        for move in data["moves"]:
            self.assertEqual(move["analysis_stage"], 1)
            self.assertEqual(move["analysis_depth"], SCREENING_DEPTH)

        # 2 plies = 3 positions screened at Stage 1, 0 Stage 2 calls
        self.assertEqual(mock_engine.analyse.call_count, 3)

    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_two_stage_blunder_triggers_stage_2_override(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock
    ) -> None:
        """Verifies a detected blunder triggers Stage 2 deep analysis."""
        def mock_analyse(board, limit=None, multipv=1):
            depth = limit.depth if limit else SCREENING_DEPTH
            mock_score = MagicMock()
            mock_score.is_mate.return_value = False

            # If White Queen is on h5, position eval drops to -3.50 pawns
            if board.piece_at(chess.H5) == chess.Piece(chess.QUEEN, chess.WHITE):
                mock_score.score.return_value = -350  # -3.50 pawns
            else:
                mock_score.score.return_value = 20    # +0.20 pawns

            return [{
                "score": MagicMock(white=MagicMock(return_value=mock_score)),
                "pv": [chess.Move.from_uci("g1f3")],
                "depth": depth,
            }]

        mock_engine = MagicMock()
        mock_engine.analyse.side_effect = mock_analyse
        mock_popen.return_value = mock_engine

        # Game with Qh5 blunder: 1. e4 e5 2. Qh5
        pgn_text = "1. e4 e5 2. Qh5 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        moves = data["moves"]
        self.assertEqual(len(moves), 3)

        # Move 1 (e4): Stage 1
        self.assertEqual(moves[0]["analysis_stage"], 1)

        # Move 3 (Qh5): Stage 2 (blunder triggered deep analysis)
        self.assertEqual(moves[2]["classification"], "BLUNDER")
        self.assertEqual(moves[2]["analysis_stage"], 2)
        self.assertEqual(moves[2]["analysis_depth"], DEEP_ANALYSIS_DEPTH)

    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    def test_post_analyze_game_stream(
        self, mock_popen: MagicMock, mock_get_exe: MagicMock
    ) -> None:
        """Tests POST /analyze/game/stream streams stage 1 move events, stage 2 candidate events, and done event."""
        def mock_analyse(board, limit=None, multipv=1):
            depth = limit.depth if limit else SCREENING_DEPTH
            mock_score = MagicMock()
            mock_score.is_mate.return_value = False

            # If White Queen is on h5, position eval drops to -3.50 pawns (blunder)
            if board.piece_at(chess.H5) == chess.Piece(chess.QUEEN, chess.WHITE):
                mock_score.score.return_value = -350
            else:
                mock_score.score.return_value = 20

            return [{
                "score": MagicMock(white=MagicMock(return_value=mock_score)),
                "pv": [chess.Move.from_uci("g1f3")],
                "depth": depth,
            }]

        mock_engine = MagicMock()
        mock_engine.analyse.side_effect = mock_analyse
        mock_popen.return_value = mock_engine

        pgn_text = "1. e4 e5 2. Qh5 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game/stream", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers.get("content-type", ""))

        raw_events = [line.strip() for line in response.text.split("\n") if line.strip().startswith("data:")]
        parsed_events = [json.loads(line[len("data:"):].strip()) for line in raw_events]

        stage1_events = [e for e in parsed_events if e.get("type") == "move" and e.get("stage") == 1]
        stage2_events = [e for e in parsed_events if e.get("type") == "move" and e.get("stage") == 2]
        done_events = [e for e in parsed_events if e.get("type") == "done"]

        # Assert: a "move" event at stage 1 for every index (0, 1, 2)
        self.assertEqual([e["index"] for e in stage1_events], [0, 1, 2])
        for me in stage1_events:
            self.assertIn("move", me)
            self.assertIn("move_san", me["move"])

        # Assert: at least one stage-2 event for a blunder PGN
        self.assertGreaterEqual(len(stage2_events), 1)
        self.assertEqual(stage2_events[0]["index"], 2)
        self.assertEqual(stage2_events[0]["move"]["classification"], "BLUNDER")

        # Assert: a final "done" event
        self.assertEqual(len(done_events), 1)
        self.assertIn("summary", done_events[0])
        self.assertIn("total_blunders", done_events[0]["summary"])

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish process crashed"))
    def test_post_analyze_move_fallback_on_stockfish_error(self, mock_analyze: MagicMock) -> None:
        """Verifies that Stockfish runtime errors trigger lightweight engine fallback, log warning, and set analysis_degraded."""
        fen_before = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        payload = {
            "fen_before": fen_before,
            "move": "e4",
            "player_level": "intermediate",
            "use_llm": False,
        }

        with self.assertLogs("backend.api.routes.analyze", level="WARNING") as cm:
            response = self.client.post("/analyze/move", json=payload)

        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Check analysis_degraded and actual depth
        self.assertTrue(data["analysis_degraded"])
        # For single-move (/move route runs stage 2), fallback depth is 20
        self.assertEqual(data["analysis_depth"], 20)
        self.assertEqual(data["move_san"], "e4")

        # Check that warning was logged with exception and move/FEN info
        log_output = " ".join(cm.output)
        self.assertIn("Stockfish analysis failed", log_output)
        self.assertIn("e4", log_output)
        self.assertIn(fen_before, log_output)
        self.assertIn("Stockfish process crashed", log_output)

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.StockfishSession", side_effect=RuntimeError("StockfishSession should not be called"))
    @patch("backend.api.routes.analyze.get_explanation", return_value="Test text. Lesson: Test lesson.")
    def test_post_analyze_explain_success_no_stockfish(
        self, mock_get_explanation: MagicMock, mock_session: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Verifies 200 with explanation_source == 'llm' and no Stockfish call happens."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        payload = {
            "fen_before": fen_before,
            "move": "Qh5",
            "eval_before": 0.8,
            "eval_after": -3.5,
            "best_move": "d2d4",
            "pv": ["d2d4"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["explanation_source"], "llm")
        self.assertEqual(data["explanation"], "Test text.")
        self.assertEqual(data["lesson"], "Test lesson.")
        mock_get_explanation.assert_called_once()
        mock_session.assert_not_called()
        mock_analyze.assert_not_called()

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.StockfishSession", side_effect=RuntimeError("StockfishSession should not be called"))
    @patch("backend.api.routes.analyze.get_explanation", return_value="Test text. Lesson: Test lesson.")
    def test_post_analyze_explain_cached_second_request(
        self, mock_get_explanation: MagicMock, mock_session: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Verifies a second identical request does not call get_explanation again."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        payload = {
            "fen_before": fen_before,
            "move": "Qh5",
            "eval_before": 0.8,
            "eval_after": -3.5,
            "best_move": "d2d4",
            "pv": ["d2d4"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
        }
        res1 = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(mock_get_explanation.call_count, 1)

        res2 = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(mock_get_explanation.call_count, 1)

    @patch("backend.api.routes.analyze.get_explanation", return_value="Test text. Lesson: Test lesson.")
    def test_post_analyze_explain_rate_limit(self, mock_get_explanation: MagicMock) -> None:
        """With EXPLAIN_MAX_PER_HOUR patched to 2 and different moves, the 3rd request from same IP returns 429."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        moves = ["Qh5", "Qf3", "Qe2"]

        with patch("backend.api.routes.analyze.EXPLAIN_MAX_PER_HOUR", 2):
            for i, mv in enumerate(moves):
                payload = {
                    "fen_before": fen_before,
                    "move": mv,
                    "eval_before": 0.8,
                    "eval_after": -3.5,
                    "best_move": "d2d4",
                    "pv": ["d2d4"],
                    "analysis_stage": 1,
                    "analysis_depth": 15,
                    "player_level": "intermediate",
                }
                res = self.client.post("/analyze/explain", json=payload)
                if i < 2:
                    self.assertEqual(res.status_code, 200)
                else:
                    self.assertEqual(res.status_code, 429)
                    self.assertIn("Explanation limit reached", res.json()["detail"])

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_game_lichess_eval_for_non_book_moves(
        self, mock_cloud_eval: MagicMock, mock_lookup: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Asserts every non-book move has eval_source == 'lichess', analysis_stage == 2, and Stockfish analyze was never called."""
        mock_cloud_eval.return_value = StockfishResult(
            eval=0.3, best_move="e4", pv=["e2e4"], depth=40
        )
        pgn_text = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        moves = data["moves"]
        self.assertEqual(len(moves), 6)
        for m in moves:
            self.assertEqual(m["eval_source"], "lichess")
            self.assertEqual(m["analysis_stage"], 2)

        mock_analyze.assert_not_called()

    @patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish")
    @patch("chess.engine.SimpleEngine.popen_uci")
    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_game_consecutive_miss_cutoff(
        self, mock_cloud_eval: MagicMock, mock_lookup: MagicMock, mock_popen: MagicMock, mock_get_exe: MagicMock
    ) -> None:
        """Asserts get_cloud_eval returning None on a 6+ move non-book game is called exactly 2 times (cutoff) and moves have eval_source == 'stockfish'."""
        mock_cloud_eval.side_effect = lambda fen: None

        mock_score = MagicMock()
        mock_score.is_mate.return_value = False
        mock_score.score.return_value = 10

        mock_engine = MagicMock()
        mock_engine.analyse.return_value = [{
            "score": MagicMock(white=MagicMock(return_value=mock_score)),
            "pv": [chess.Move.from_uci("g1f3")],
            "depth": SCREENING_DEPTH,
        }]
        mock_popen.return_value = mock_engine

        pgn_text = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        moves = data["moves"]
        self.assertEqual(len(moves), 6)
        for m in moves:
            self.assertEqual(m["eval_source"], "stockfish")

        self.assertEqual(mock_cloud_eval.call_count, 2)

    @patch("backend.api.routes.analyze.analyze")
    @patch("backend.api.routes.analyze.lookup_opening", return_value=None)
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_game_mixed_lichess_stockfish_move_re_evaluates(
        self, mock_cloud_eval: MagicMock, mock_lookup: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Asserts mixed moves re-evaluate Lichess side with Stockfish and set eval_source='stockfish'."""
        cloud_calls = 0

        def mock_cloud(fen: str):
            nonlocal cloud_calls
            cloud_calls += 1
            if cloud_calls <= 3:
                return StockfishResult(eval=0.5, best_move="e4", pv=["e2e4"], depth=40)
            return None

        mock_cloud_eval.side_effect = mock_cloud
        mock_analyze.return_value = StockfishResult(
            eval=0.9, best_move="Nf3", pv=["g1f3"], depth=SCREENING_DEPTH
        )

        pgn_text = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *"
        payload = {"pgn": pgn_text, "player_level": "intermediate", "use_llm": False}

        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        moves = data["moves"]

        # Move 0: lichess -> lichess
        self.assertEqual(moves[0]["eval_source"], "lichess")
        # Move 1: lichess -> lichess
        self.assertEqual(moves[1]["eval_source"], "lichess")

        # Move 2: before position (pos 2) is Lichess, after position (pos 3) is Stockfish
        mixed_move = moves[2]
        self.assertEqual(mixed_move["eval_source"], "stockfish")
        self.assertEqual(mixed_move["eval_before"], 0.9)
        self.assertNotEqual(mixed_move["eval_before"], 0.5)

    @patch("backend.api.routes.analyze.analyze")
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_move_quick_both_lichess_hits(
        self, mock_cloud_eval: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """quick + both Lichess hits -> eval_source 'lichess', Stockfish never called"""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        mock_cloud_eval.return_value = StockfishResult(
            eval=0.4, best_move="d2d4", pv=["d2d4"], depth=40
        )

        payload = {
            "fen_before": fen_before,
            "move": "d4",
            "player_level": "intermediate",
            "tier": "quick",
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["eval_source"], "lichess")
        self.assertEqual(data["analysis_stage"], 2)
        mock_analyze.assert_not_called()

    @patch("backend.api.routes.analyze.analyze")
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_move_quick_one_lichess_miss(
        self, mock_cloud_eval: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """quick + one Lichess miss -> eval_source 'stockfish' for both sides"""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        mock_cloud_eval.side_effect = [
            StockfishResult(eval=0.4, best_move="d2d4", pv=["d2d4"], depth=40),
            None,
        ]
        mock_analyze.return_value = StockfishResult(
            eval=0.5, best_move="d2d4", pv=["d2d4"], depth=SCREENING_DEPTH
        )

        payload = {
            "fen_before": fen_before,
            "move": "d4",
            "player_level": "intermediate",
            "tier": "quick",
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["eval_source"], "stockfish")
        self.assertEqual(data["analysis_stage"], 1)
        self.assertEqual(mock_analyze.call_count, 2)

    @patch("backend.api.routes.analyze.get_explanation")
    @patch("backend.api.routes.analyze.analyze")
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_move_quick_llm_never_called(
        self,
        mock_cloud_eval: MagicMock,
        mock_analyze: MagicMock,
        mock_get_explanation: MagicMock,
    ) -> None:
        """quick -> the LLM is never called"""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        mock_cloud_eval.return_value = StockfishResult(
            eval=0.4, best_move="d2d4", pv=["d2d4"], depth=40
        )

        payload = {
            "fen_before": fen_before,
            "move": "d4",
            "player_level": "intermediate",
            "tier": "quick",
            "use_llm": True,
            "api_key": "dummy_key",
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["explanation_source"], "template")
        mock_get_explanation.assert_not_called()

    @patch("backend.api.routes.analyze.analyze")
    @patch("backend.api.routes.analyze.get_cloud_eval")
    def test_post_analyze_move_deep_uses_stockfish(
        self, mock_cloud_eval: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """deep -> Stockfish is used"""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        mock_analyze.return_value = StockfishResult(
            eval=0.6, best_move="d2d4", pv=["d2d4"], depth=DEEP_ANALYSIS_DEPTH
        )

        payload = {
            "fen_before": fen_before,
            "move": "d4",
            "player_level": "intermediate",
            "tier": "deep",
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["eval_source"], "stockfish")
        self.assertEqual(data["analysis_stage"], 2)
        mock_cloud_eval.assert_not_called()
        self.assertEqual(mock_analyze.call_count, 2)

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.StockfishSession", side_effect=RuntimeError("StockfishSession should not be called"))
    @patch("backend.api.routes.analyze.get_explanation", return_value="Text. Lesson: L.")
    def test_post_analyze_explain_book_move_with_llm(
        self, mock_get_explanation: MagicMock, mock_session: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """explain route with a book move and use_llm: get_explanation patched to return 'Text. Lesson: L.' gives explanation_source 'llm' and explanation 'Text.'."""
        payload = {
            "fen_before": chess.STARTING_FEN,
            "move": "d4",
            "eval_before": 0.2,
            "eval_after": 0.3,
            "best_move": "d2d4",
            "pv": ["d2d4", "d7d5"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["explanation_source"], "llm")
        self.assertEqual(data["explanation"], "Text.")
        self.assertEqual(data["lesson"], "L.")
        mock_get_explanation.assert_called_once()

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.StockfishSession", side_effect=RuntimeError("StockfishSession should not be called"))
    @patch("backend.api.routes.analyze.get_explanation", return_value=None)
    def test_post_analyze_explain_book_move_llm_fallback_to_book(
        self, mock_get_explanation: MagicMock, mock_session: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """explain route with a book move and use_llm: get_explanation returning None gives explanation_source 'book'."""
        payload = {
            "fen_before": chess.STARTING_FEN,
            "move": "d4",
            "eval_before": 0.2,
            "eval_after": 0.3,
            "best_move": "d2d4",
            "pv": ["d2d4", "d7d5"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["explanation_source"], "book")
        self.assertIn("Theoretical book move", data["explanation"])
        mock_get_explanation.assert_called_once()

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.StockfishSession", side_effect=RuntimeError("StockfishSession should not be called"))
    @patch("backend.api.routes.analyze.get_explanation", return_value="Explanation text. Lesson: Take care.")
    def test_post_analyze_explain_with_classification_override(
        self, mock_get_explanation: MagicMock, mock_session: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Verifies classification_override sets the label in prompt and response."""
        payload = {
            "fen_before": chess.STARTING_FEN,
            "move": "e4",
            "eval_before": 0.2,
            "eval_after": 0.2,
            "best_move": "e2e4",
            "pv": ["e2e4"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
            "classification_override": "MISS",
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["classification"], "MISS")
        prompt_passed = mock_get_explanation.call_args[1]["prompt"]
        self.assertIn("MISS", prompt_passed)

    @patch("backend.api.routes.analyze.analyze")
    def test_post_analyze_game_book_move_source_book_even_with_llm(self, mock_analyze: MagicMock) -> None:
        """Existing /analyze/game paths still return explanation_source 'book' for book moves."""
        mock_analyze.return_value = StockfishResult(
            eval=+0.2, best_move="Nf3", pv=["Nf3"], depth=15
        )
        pgn_text = "1. e4 e5 *"
        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": True,
        }
        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        first_move = data["moves"][0]
        self.assertTrue(first_move["opening_book_hit"])
        self.assertEqual(first_move["explanation_source"], "book")

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Stockfish analyze should not be called"))
    @patch("backend.api.routes.analyze.get_cloud_eval", side_effect=RuntimeError("get_cloud_eval should not be called"))
    def test_post_analyze_game_evals_opera_game_success(
        self, mock_cloud: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Opera Game with client-provided evaluations returns 200, 33 moves, every eval_source 'client', no LLM."""
        import io
        import chess.pgn

        opera_pgn = (
            "1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 "
            "7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 "
            "12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 "
            "16. Qb8+ Nxb8 17. Rd8#"
        )

        game = chess.pgn.read_game(io.StringIO(opera_pgn))
        assert game is not None
        board = game.board()
        fens = [board.fen()]
        for move in game.mainline_moves():
            board.push(move)
            fens.append(board.fen())

        self.assertEqual(len(fens), 34)

        positions = []
        for i, fen in enumerate(fens):
            cp_val = 10000 if i == len(fens) - 1 else 30
            positions.append({
                "fen": fen,
                "depth": 15,
                "cp": cp_val,
                "mate": None,
                "best_move": "",
                "pv": [],
                "stage": 1,
            })

        payload = {
            "pgn": opera_pgn,
            "player_level": "intermediate",
            "positions": positions,
        }

        response = self.client.post("/analyze/game/evals", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(len(data["moves"]), 33)
        for m in data["moves"]:
            self.assertEqual(m["eval_source"], "client")
            self.assertNotEqual(m["explanation_source"], "llm")

    def test_post_analyze_game_evals_wrong_positions_count(self) -> None:
        """Positions length mismatch returns 422."""
        opera_pgn = (
            "1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 "
            "7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 "
            "12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 "
            "16. Qb8+ Nxb8 17. Rd8#"
        )
        payload = {
            "pgn": opera_pgn,
            "player_level": "intermediate",
            "positions": [{"fen": chess.STARTING_FEN, "depth": 10, "cp": 0}],
        }
        response = self.client.post("/analyze/game/evals", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("positions length mismatch", response.json()["detail"])

    def test_post_analyze_game_evals_wrong_fen(self) -> None:
        """One wrong position EPD returns 422 with 'position mismatch at {i}'."""
        import io
        import chess.pgn

        opera_pgn = (
            "1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 "
            "7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 "
            "12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 "
            "16. Qb8+ Nxb8 17. Rd8#"
        )
        game = chess.pgn.read_game(io.StringIO(opera_pgn))
        assert game is not None
        board = game.board()
        fens = [board.fen()]
        for move in game.mainline_moves():
            board.push(move)
            fens.append(board.fen())

        positions = []
        for i, fen in enumerate(fens):
            positions.append({
                "fen": fen if i != 5 else chess.STARTING_FEN,
                "depth": 15,
                "cp": 30,
            })

        payload = {
            "pgn": opera_pgn,
            "player_level": "intermediate",
            "positions": positions,
        }
        response = self.client.post("/analyze/game/evals", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("position mismatch at 5", response.json()["detail"])

    def test_post_analyze_game_evals_800_positions_limit(self) -> None:
        """800 positions exceeds maximum allowed length (700) and returns 422."""
        payload = {
            "pgn": "1. e4 e5 *",
            "player_level": "intermediate",
            "positions": [{"fen": chess.STARTING_FEN, "depth": 10, "cp": 0}] * 800,
        }
        response = self.client.post("/analyze/game/evals", json=payload)
        self.assertEqual(response.status_code, 422)

    @patch("backend.api.routes.analyze.analyze", side_effect=RuntimeError("Engine should not be called"))
    @patch("backend.api.routes.analyze.get_cloud_eval", side_effect=RuntimeError("get_cloud_eval should not be called"))
    def test_post_analyze_move_with_client_evals_success(
        self, mock_cloud: MagicMock, mock_analyze: MagicMock
    ) -> None:
        """Valid client evals on /analyze/move return 200, eval_source 'client', without calling engine."""
        fen_before = chess.STARTING_FEN
        board = chess.Board(fen_before)
        board.push_san("e4")
        fen_after = board.fen()

        payload = {
            "fen_before": fen_before,
            "move": "e4",
            "player_level": "intermediate",
            "eval_before": {"fen": fen_before, "depth": 15, "cp": 30, "stage": 1},
            "eval_after": {"fen": fen_after, "depth": 15, "cp": 30, "stage": 1},
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["eval_source"], "client")
        self.assertEqual(data["move_san"], "e4")

    def test_post_analyze_move_client_evals_fen_mismatch(self) -> None:
        """FEN mismatch on /analyze/move returns 422 'position mismatch'."""
        fen_before = chess.STARTING_FEN
        payload = {
            "fen_before": fen_before,
            "move": "e4",
            "player_level": "intermediate",
            "eval_before": {"fen": fen_before, "depth": 15, "cp": 30, "stage": 1},
            "eval_after": {"fen": fen_before, "depth": 15, "cp": 30, "stage": 1},  # mismatch with fen after e4
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("position mismatch", response.json()["detail"])

    def test_post_analyze_move_client_evals_only_one_eval(self) -> None:
        """Only eval_before provided on /analyze/move returns 422 'both evals required'."""
        fen_before = chess.STARTING_FEN
        payload = {
            "fen_before": fen_before,
            "move": "e4",
            "player_level": "intermediate",
            "eval_before": {"fen": fen_before, "depth": 15, "cp": 30, "stage": 1},
        }
        response = self.client.post("/analyze/move", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("both evals required", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
