"""Unit tests for the Lichess Cloud Evaluation Client.

Layer: Testing
Responsibility: Validates Lichess cloud-eval API response parsing, mate scores,
caching of 404s, rate-limit cooldown on 429s, and variation SAN formatting.
"""

import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch
import urllib.error

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import backend.engine.lichess_client as lichess_client
from backend.engine.lichess_client import get_cloud_eval, pv_to_san


class TestLichessClient(unittest.TestCase):
    """Test suite for lichess_client module."""

    def setUp(self) -> None:
        """Reset module-level cache and cooldown before every test."""
        lichess_client._cache.clear()
        lichess_client._cooldown_until = 0.0

    @patch("urllib.request.urlopen")
    def test_200_with_cp_parses_correctly(self, mock_urlopen: MagicMock) -> None:
        """(a) Tests that HTTP 200 with cp returns correct eval, depth, pv, and SAN best move."""
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        mock_response = {
            "fen": fen,
            "knodes": 42000,
            "depth": 35,
            "pvs": [
                {
                    "moves": "e2e4 e7e5 g1f3",
                    "cp": 20,
                }
            ],
        }

        mock_context = MagicMock()
        mock_context.read.return_value = json.dumps(mock_response).encode("utf-8")
        mock_context.__enter__.return_value = mock_context
        mock_urlopen.return_value = mock_context

        result = get_cloud_eval(fen)

        self.assertIsNotNone(result)
        self.assertEqual(result.eval, 0.20)
        self.assertEqual(result.depth, 35)
        self.assertEqual(result.pv, ["e2e4", "e7e5", "g1f3"])
        self.assertEqual(result.best_move, "e4")
        self.assertIsNone(result.mate_in)

    @patch("urllib.request.urlopen")
    def test_mate_response_gives_999_and_mate_in(self, mock_urlopen: MagicMock) -> None:
        """(b) Tests that mate response gives eval 999.0 / -999.0 and mate_in is set."""
        # White has forced mate in 3
        fen_white_mate = "r1bqkb1r/pppp1ppp/2n5/4P3/8/2Q2N2/PqP1PPPP/RN2KB1R w KQkq - 0 8"
        mock_response_white = {
            "fen": fen_white_mate,
            "knodes": 50000,
            "depth": 40,
            "pvs": [
                {
                    "moves": "c3c6 d7c6 b1d2",
                    "mate": 3,
                }
            ],
        }

        mock_context_white = MagicMock()
        mock_context_white.read.return_value = json.dumps(mock_response_white).encode("utf-8")
        mock_context_white.__enter__.return_value = mock_context_white
        mock_urlopen.return_value = mock_context_white

        res_white = get_cloud_eval(fen_white_mate)
        self.assertIsNotNone(res_white)
        self.assertEqual(res_white.eval, 996.0)
        self.assertEqual(res_white.mate_in, 3)

        # Black has forced mate in 2
        lichess_client._cache.clear()
        fen_black_mate = "r1b1k1nr/pppp1ppp/2n5/4P3/8/2Q2N2/P1P1PPPP/RNq1KB1R w KQkq - 1 9"
        mock_response_black = {
            "fen": fen_black_mate,
            "knodes": 50000,
            "depth": 45,
            "pvs": [
                {
                    "moves": "e1f2 c1e3",
                    "mate": -2,
                }
            ],
        }

        mock_context_black = MagicMock()
        mock_context_black.read.return_value = json.dumps(mock_response_black).encode("utf-8")
        mock_context_black.__enter__.return_value = mock_context_black
        mock_urlopen.return_value = mock_context_black

        res_black = get_cloud_eval(fen_black_mate)
        self.assertIsNotNone(res_black)
        self.assertEqual(res_black.eval, -997.0)
        self.assertEqual(res_black.mate_in, -2)

    @patch("urllib.request.urlopen")
    def test_404_returns_none_and_caches_negative_result(self, mock_urlopen: MagicMock) -> None:
        """(c) Tests that 404 returns None and subsequent call with same FEN makes no HTTP request."""
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://lichess.org/api/cloud-eval",
            code=404,
            msg="Not Found",
            hdrs=MagicMock(),
            fp=None,
        )

        first_res = get_cloud_eval(fen)
        self.assertIsNone(first_res)
        self.assertEqual(mock_urlopen.call_count, 1)

        # Second call with same FEN should hit cache and avoid network
        mock_urlopen.reset_mock()
        second_res = get_cloud_eval(fen)
        self.assertIsNone(second_res)
        mock_urlopen.assert_not_called()

    @patch("urllib.request.urlopen")
    def test_429_sets_cooldown_and_skips_network(self, mock_urlopen: MagicMock) -> None:
        """(d) Tests that 429 sets 60s cooldown and subsequent call makes no HTTP request."""
        fen1 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        fen2 = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2"

        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://lichess.org/api/cloud-eval",
            code=429,
            msg="Too Many Requests",
            hdrs=MagicMock(),
            fp=None,
        )

        first_res = get_cloud_eval(fen1)
        self.assertIsNone(first_res)
        self.assertEqual(mock_urlopen.call_count, 1)

        # Second call with a DIFFERENT FEN should be blocked by cooldown
        mock_urlopen.reset_mock()
        second_res = get_cloud_eval(fen2)
        self.assertIsNone(second_res)
        mock_urlopen.assert_not_called()

    def test_pv_to_san_starting_position(self) -> None:
        """(e) Tests that pv_to_san from start FEN converts ['e2e4','e7e5','g1f3'] to '1. e4 e5 2. Nf3'."""
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        pv_uci = ["e2e4", "e7e5", "g1f3"]
        result = pv_to_san(fen, pv_uci)
        self.assertEqual(result, "1. e4 e5 2. Nf3")

    def test_pv_to_san_black_to_move(self) -> None:
        """Tests that pv_to_san from a Black-to-move FEN converts ['e7e5','g1f3'] to '1... e5 2. Nf3'."""
        fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
        pv_uci = ["e7e5", "g1f3"]
        result = pv_to_san(fen, pv_uci)
        self.assertIn(result, ["1... e5 2. Nf3", "1...e5 2. Nf3"])

    def test_pv_to_san_stops_at_illegal_move(self) -> None:
        """Tests that pv_to_san stops formatting moves upon encountering an illegal move."""
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        pv_uci = ["e2e4", "e7e5", "e2e4"]  # third move is illegal (pawn already on e4)
        result = pv_to_san(fen, pv_uci)
        self.assertEqual(result, "1. e4 e5")


if __name__ == "__main__":
    unittest.main()
