"""Integration test suite for FastAPI /analyze endpoints.

Verifies:
2. POST /analyze/game/evals & POST /analyze/game (Opera Game with client evaluations, PGN parsing, validation)
4. POST /analyze/explain (on-demand LLM explanations, in-memory caching, rate limiting)
"""

import io
import unittest
from unittest.mock import MagicMock, patch

import chess
import chess.pgn
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes.analyze import _EXPLAIN_CACHE, _EXPLAIN_RATE_LIMIT
from backend.models import StockfishResult


class TestAPIEndpoints(unittest.TestCase):
    """Integration test suite for the Chess Inference Engine API routes."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        _EXPLAIN_CACHE.clear()
        _EXPLAIN_RATE_LIMIT.clear()

    def test_removed_classification_routes(self):
        for path in ("/analyze/move", "/analyze/fast"):
            self.assertEqual(self.client.post(path, json={}).status_code, 404)




    def test_post_analyze_game_pgn(self) -> None:
        """Tests POST /analyze/game rejects raw PGN without evals (422) and accepts with evals (200)."""
        pgn_text = '[Event "Casual Game"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 *'

        payload = {
            "pgn": pgn_text,
            "player_level": "intermediate",
            "use_llm": False,
        }

        # Raw PGN without evaluations returns 422 per architectural decision 2
        response = self.client.post("/analyze/game", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("Client engine evaluations required", response.json()["detail"])

        # When evaluations are supplied, returns 200 with full review
        fens = [
            chess.STARTING_FEN,
            "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
            "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
            "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2",
            "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
            "r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
        ]
        payload["positions"] = [{"fen": f, "depth": 10, "cp": 20, "stage": 1} for f in fens]
        res_with_evals = self.client.post("/analyze/game", json=payload)
        self.assertEqual(res_with_evals.status_code, 200)
        data = res_with_evals.json()
        self.assertIn("game_id", data)
        self.assertEqual(len(data["moves"]), 6)
        self.assertIn("summary", data)
        self.assertIn("total_blunders", data["summary"])


    def test_post_analyze_game_evals_opera_game_success(self) -> None:
        """Opera Game with client-provided evaluations returns 200, 33 moves, eval_source 'client'."""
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
        """800 positions exceeds maximum allowed limit and returns 422."""
        payload = {
            "pgn": "1. e4 e5 *",
            "player_level": "intermediate",
            "positions": [{"fen": chess.STARTING_FEN, "depth": 10, "cp": 0}] * 805,
        }
        response = self.client.post("/analyze/game/evals", json=payload)
        self.assertEqual(response.status_code, 422)



    @patch("backend.api.routes.analyze.get_explanation", return_value={"headline": "A closer look", "because": "Nf3 brings out the knight and targets the undefended e5 pawn.", "line": "Nf3", "lesson": "Test lesson."})
    def test_post_analyze_explain_success(
        self, mock_get_explanation: MagicMock
    ) -> None:
        """Verifies 200 with explanation_source == 'llm' using client facts."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        payload = {
            "fen_before": fen_before,
            "move": "Nf3",
            "eval_before": 0.8,
            "eval_after": 0.8,
            "best_move": "g1f3",
            "pv": ["g1f3"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["explanation_source"], "llm")
        self.assertEqual(data["explanation"], "Nf3 brings out the knight and targets the undefended e5 pawn.")
        self.assertEqual(data["lesson"], "Test lesson.")
        mock_get_explanation.assert_called_once()

    @patch("backend.api.routes.analyze.get_explanation", return_value={"headline": "A closer look", "because": "Nf3 brings out the knight and targets the undefended e5 pawn.", "line": "Nf3", "lesson": "Test lesson."})
    def test_post_analyze_explain_cached_second_request(
        self, mock_get_explanation: MagicMock
    ) -> None:
        """Verifies a second identical request does not call get_explanation again."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        payload = {
            "fen_before": fen_before,
            "move": "Nf3",
            "eval_before": 0.8,
            "eval_after": 0.8,
            "best_move": "g1f3",
            "pv": ["g1f3"],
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

    @patch("backend.api.routes.analyze.get_explanation", return_value={"headline": "A closer look", "because": "Qh5 misses a chance. d4 would attack the e5 pawn and occupy the centre.", "line": "d4", "lesson": "Test lesson."})
    def test_post_analyze_explain_rate_limit(self, mock_get_explanation: MagicMock) -> None:
        """With EXPLAIN_MAX_PER_HOUR patched to 2, the 3rd request falls back gracefully to template with rate_limited=True."""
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
                self.assertEqual(res.status_code, 200)
                data = res.json()
                if i < 2:
                    self.assertFalse(data.get("rate_limited", False))
                else:
                    # 3rd request exceeds limit: gracefully degraded to template without 429
                    self.assertTrue(data.get("rate_limited", False))
                    self.assertEqual(data["explanation_source"], "template")
                    self.assertTrue(len(data["explanation"]) > 0)

    @patch("backend.api.routes.analyze.get_explanation", return_value={"headline": "Opening move", "because": "e4 occupies the centre and gives the queen on d1 more room.", "line": "e4", "lesson": "Book lesson."})
    def test_post_analyze_explain_book_move_with_llm(self, mock_get_explanation: MagicMock) -> None:
        """Book move on /analyze/explain calls LLM and returns explanation_source 'llm'."""
        fen_before = chess.STARTING_FEN
        payload = {
            "fen_before": fen_before,
            "move": "e4",
            "eval_before": 0.2,
            "eval_after": 0.2,
            "best_move": "e4",
            "pv": ["e4"],
            "analysis_stage": 1,
            "analysis_depth": 15,
            "player_level": "intermediate",
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["explanation_source"], "llm")
        self.assertEqual(data["explanation"], "e4 occupies the centre and gives the queen on d1 more room.")
        self.assertEqual(data["lesson"], "Book lesson.")
        mock_get_explanation.assert_called_once()

    @patch("backend.api.routes.analyze.get_explanation", return_value={"explanation": "Overridden move.", "lesson": "Lesson text."})
    def test_post_analyze_explain_with_classification_override(
        self, mock_get_explanation: MagicMock
    ) -> None:
        """A frontend classification mismatch is reported and the backend grade wins."""
        fen_before = chess.STARTING_FEN
        payload = {
            "fen_before": fen_before,
            "move": "e4",
            "eval_before": 0.2,
            "eval_after": 0.2,
            "best_move": "e4",
            "pv": ["e4"],
            "player_level": "intermediate",
            "classification_override": "MISTAKE",
            "debug": True,
        }
        response = self.client.post("/analyze/explain", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["classification"], "BOOK")
        self.assertIn("classification_mismatch", data["warnings"])
        self.assertEqual(data["debug"]["classification"]["frontend"], "MISTAKE")
        self.assertEqual(data["debug"]["classification"]["backend"], "BOOK")


if __name__ == "__main__":
    unittest.main()
