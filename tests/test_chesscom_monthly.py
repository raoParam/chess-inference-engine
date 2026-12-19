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
    def test_full_archive_and_explicit_limit(self):
        service = ChessComService()
        games = [dict(SAMPLE_GAME, uuid=str(i), end_time=i) for i in range(75)]
        with patch.object(service, "validate_profile", return_value=ChessComProfileSchema(username="param_2904")), patch.object(
            service, "_monthly_archive", return_value=(games, False)
        ):
            _, full, count, _, _, _ = service.recent_games("param_2904", year=2026, month=11)
            _, limited, _, _, _, _ = service.recent_games("param_2904", limit=50, year=2026, month=11)
        self.assertEqual(count, 75)
        self.assertEqual(len(full), 75)
        self.assertEqual(len(limited), 50)
        self.assertEqual(full[0].uuid, "74")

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

    def test_opening_slug_preserves_apostrophes_and_draw_result(self):
        service = ChessComService()
        raw = dict(
            SAMPLE_GAME,
            pgn=SAMPLE_GAME["pgn"].replace("1-0", "1/2-1/2"),
            eco="https://www.chess.com/openings/Kings-Fianchetto-Opening",
            white=dict(SAMPLE_GAME["white"], result="timevsinsufficient"),
        )
        game = service._normalize_game(raw, "param_2904")
        self.assertEqual(game.opening_name, "King's Fianchetto Opening")
        self.assertEqual(game.player_result, "draw")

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

    def test_player_statistics_return_standard_time_controls(self):
        client = TestClient(app)
        rapid = {"last": {"rating": 1500, "date": 1793590301},
                 "record": {"win": 12, "draw": 3, "loss": 5}}
        payload = {"chess_rapid": rapid, "chess960_daily": {"record": {"win": 10}}}
        with patch("backend.api.routes.chesscom.service._get_json", return_value=(payload, False)) as fetch:
            response = client.get("/chesscom/stats/Param_2904")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"rapid": rapid})
        fetch.assert_called_once_with(
            "/player/param_2904/stats", cache_key="stats:param_2904", force_refresh=False
        )


if __name__ == "__main__":
    unittest.main()
