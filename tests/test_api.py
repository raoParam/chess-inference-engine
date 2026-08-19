"""Integration and unit tests for FastAPI analysis endpoints.

Layer: Testing
Responsibility: Validates POST /analyze/move and POST /analyze/game endpoints,
pipeline integration across Layers 1-4, and HTTP error responses.
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.api.main import app
from backend.models import StockfishResult


class TestAPIEndpoints(unittest.TestCase):
    """Test suite for API endpoints."""

    def setUp(self) -> None:
        self.client = TestClient(app)

    @patch("backend.api.routes.analyze.analyze")
    def test_post_analyze_move_qh5_blunder(self, mock_analyze: MagicMock) -> None:
        """Tests POST /analyze/move correctly classifies Qh5 as a BLUNDER."""
        # 1. e4 e5 (Black has Nf6 on f6), White plays Qh5
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"

        def mock_engine_analyze(fen: str, depth: int = 20) -> StockfishResult:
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


if __name__ == "__main__":
    unittest.main()
