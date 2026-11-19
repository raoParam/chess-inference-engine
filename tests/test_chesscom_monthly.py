import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.api.main import app
from backend.integrations.chesscom import ChessComService
from backend.models import ChessComProfileSchema


SAMPLE_GAME = {
    "url": "https://www.chess.com/game/live/186375541276",
    "pgn": (
        '[Event "Live Chess"]\n[White "Param_2904"]\n[Black "Spiffinator"]\n'
        '[Result "1-0"]\n[ECO "D21"]\n\n1. d4 d5 1-0'
    ),
    "time_control": "180",
    "end_time": 1793590301,
    "rated": True,
    "uuid": "92c02014-d66d-11f1-8747-63457701000f",
    "time_class": "blitz",
    "white": {
        "rating": 1567,
        "result": "win",
        "username": "Param_2904",
    },
    "black": {
        "rating": 1559,
        "result": "resigned",
        "username": "Spiffinator",
    },
    "eco": "https://www.chess.com/openings/Queens-Gambit-Accepted-Rosenthal-Variation",
}


class TestChessComMonthlyArchive(unittest.TestCase):
    def test_normalizes_param_vs_spiffinator_results_and_opening(self):
        service = ChessComService()
        game = service._normalize_game(SAMPLE_GAME, "param_2904")

        self.assertEqual(game.uuid, "92c02014-d66d-11f1-8747-63457701000f")
        self.assertEqual(game.player_result, "win")
        self.assertEqual(game.white.rating, 1567)
        self.assertEqual(game.black.rating, 1559)
        self.assertEqual(game.opening_name, "Queen's Gambit Accepted: Rosenthal Variation")
        self.assertEqual(game.eco, "D21")
        self.assertEqual(game.result, "1-0")

    def test_normalizes_black_loss_as_loss_not_draw(self):
        service = ChessComService()
        game = service._normalize_game(SAMPLE_GAME, "spiffinator")

        self.assertEqual(game.player_result, "loss")

    def test_sync_accepts_explicit_month_and_returns_outer_games_only(self):
        client = TestClient(app)
        with patch("backend.api.routes.chesscom.service.recent_games") as recent:
            recent.return_value = (
                ChessComProfileSchema(username="param_2904"),
                [],
                0,
                2026,
                11,
                False,
            )
            response = client.post(
                "/chesscom/sync",
                json={"username": "Param_2904", "limit": 30, "year": 2026, "month": 11},
            )

        self.assertEqual(response.status_code, 200)
        recent.assert_called_once_with("Param_2904", 30, force_refresh=False, year=2026, month=11)
        data = response.json()
        self.assertEqual(data["year"], 2026)
        self.assertEqual(data["month"], 11)
        self.assertEqual(data["games"], [])


if __name__ == "__main__":
    unittest.main()
