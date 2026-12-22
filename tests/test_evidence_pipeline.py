"""Integration and unit tests for the canonical versioned AnalysisEvidence v1.0 pipeline.

Verifies:
1. POST /analyze/evidence/game with full multi-move AnalysisEvidenceSchema (v1.0)
2. Edge cases and schema validation (empty moves, illegal moves, FEN mismatch)
3. POST /analyze/evidence/move with single-move evidence
4. POST /analyze/evidence/explain:
   - Successful LLM explanation
   - Rate limit fallback to deterministic template with rate_limited=True
   - LLM failure fallback to deterministic template with rate_limited=False
"""

import unittest
from unittest.mock import MagicMock, patch

import chess
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes.analyze import _EXPLAIN_CACHE, _EXPLAIN_RATE_LIMIT
from backend.models import (
    AnalysisEvidenceSchema,
    EngineCandidateLineSchema,
    ExplainEvidenceRequest,
    MoveAnalysisEvidenceRequest,
    MoveEvidenceSchema,
    PositionEvalEvidenceSchema,
)


class TestEvidencePipeline(unittest.TestCase):
    """Test suite for versioned evidence analysis endpoints."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        _EXPLAIN_CACHE.clear()
        _EXPLAIN_RATE_LIMIT.clear()

    def _sample_qh5_evidence(self) -> MoveEvidenceSchema:
        fen_b = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        board = chess.Board(fen_b)
        board.push_san("Qh5")
        fen_a = board.fen()

        return MoveEvidenceSchema(
            index=4,
            turn="w",
            san="Qh5",
            uci="d1h5",
            fen_before=fen_b,
            fen_after=fen_a,
            eval_before=PositionEvalEvidenceSchema(
                score_cp=80,
                mate_in=None,
                depth=15,
                best_move_uci="d2d4",
                best_move_san="d4",
                pv=["d2d4"],
                alt_lines=[],
            ),
            eval_after=PositionEvalEvidenceSchema(
                score_cp=-350,
                mate_in=None,
                depth=15,
                best_move_uci="f6h5",
                best_move_san="Nxh5",
                pv=["f6h5"],
                alt_lines=[],
            ),
            stage=2,
            time_spent_ms=800,
        )

    def test_explicit_played_line_is_used_for_classification(self):
        evidence = self._sample_qh5_evidence()
        evidence.eval_before.played_line = EngineCandidateLineSchema(
            multipv=1, depth=15, score_cp=75, best_move_uci=evidence.uci, pv=[evidence.uci]
        )
        response = self.client.post("/analyze/evidence/move", json={
            "schema_version": "1.0", "move_evidence": evidence.model_dump()
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["classification"], "EXCELLENT")
        self.assertLess(response.json()["ep_loss"], 0.02)

    def test_post_analyze_evidence_game_success(self) -> None:
        """Tests POST /analyze/evidence/game processes complete game evidence without raw PGN."""
        fen0 = chess.STARTING_FEN
        b = chess.Board(fen0)
        b.push_san("e4")
        fen1 = b.fen()
        b.push_san("e5")
        fen2 = b.fen()
        b.push_san("Nf3")
        fen3 = b.fen()
        b.push_san("Nc6")
        fen4 = b.fen()

        moves = [
            MoveEvidenceSchema(
                index=0,
                turn="w",
                san="e4",
                uci="e2e4",
                fen_before=fen0,
                fen_after=fen1,
                eval_before=PositionEvalEvidenceSchema(score_cp=20, depth=12, best_move_uci="e2e4", pv=["e2e4"]),
                eval_after=PositionEvalEvidenceSchema(score_cp=20, depth=12, best_move_uci="e7e5", pv=["e7e5"]),
            ),
            MoveEvidenceSchema(
                index=1,
                turn="b",
                san="e5",
                uci="e7e5",
                fen_before=fen1,
                fen_after=fen2,
                eval_before=PositionEvalEvidenceSchema(score_cp=20, depth=12, best_move_uci="e7e5", pv=["e7e5"]),
                eval_after=PositionEvalEvidenceSchema(score_cp=20, depth=12, best_move_uci="g1f3", pv=["g1f3"]),
            ),
            MoveEvidenceSchema(
                index=2,
                turn="w",
                san="Nf3",
                uci="g1f3",
                fen_before=fen2,
                fen_after=fen3,
                eval_before=PositionEvalEvidenceSchema(score_cp=20, depth=12, best_move_uci="g1f3", pv=["g1f3"]),
                eval_after=PositionEvalEvidenceSchema(score_cp=25, depth=12, best_move_uci="b8c6", pv=["b8c6"]),
            ),
            MoveEvidenceSchema(
                index=3,
                turn="b",
                san="Nc6",
                uci="b8c6",
                fen_before=fen3,
                fen_after=fen4,
                eval_before=PositionEvalEvidenceSchema(score_cp=25, depth=12, best_move_uci="b8c6", pv=["b8c6"]),
                eval_after=PositionEvalEvidenceSchema(score_cp=25, depth=12, best_move_uci="f1c4", pv=["f1c4"]),
            ),
        ]

        payload = {
            "schema_version": "1.0",
            "client_engine": {
                "name": "Stockfish 19 Lite",
                "version": "19.0.0",
                "build": "wasm-single-threaded",
                "hash_mb": 16,
                "total_time_ms": 1200,
            },
            "game_metadata": {
                "white": "Player1",
                "black": "Player2",
                "event": "Test Event",
            },
            "moves": [m.model_dump() for m in moves],
        }

        response = self.client.post("/analyze/evidence/game", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["schema_version"], "1.0")
        self.assertIn("game_id", data)
        self.assertEqual(len(data["moves"]), 4)
        self.assertIn("summary", data)
        self.assertEqual(data["summary"]["total_blunders"], 0)

        # Check move 0 details
        m0 = data["moves"][0]
        self.assertEqual(m0["san"], "e4")
        self.assertEqual(m0["uci"], "e2e4")
        self.assertTrue(m0["classification"] in ("BOOK", "BEST"))
        self.assertIn("position_delta", m0)
        self.assertIn("concepts_matched", m0)
        self.assertIn("reasoning_chain", m0)
        self.assertTrue(len(m0["explanation"]) > 0)

    def test_post_analyze_evidence_game_empty_moves_422(self) -> None:
        """Empty moves list returns 422 Unprocessable Content."""
        payload = {
            "schema_version": "1.0",
            "moves": [],
        }
        response = self.client.post("/analyze/evidence/game", json=payload)
        self.assertEqual(response.status_code, 422)

    def test_post_analyze_evidence_game_fen_mismatch_422(self) -> None:
        """FEN after mismatch with actual move execution returns 422."""
        fen0 = chess.STARTING_FEN
        payload = {
            "schema_version": "1.0",
            "moves": [
                {
                    "index": 0,
                    "turn": "w",
                    "san": "e4",
                    "uci": "e2e4",
                    "fen_before": fen0,
                    "fen_after": fen0,  # Corrupted FEN after (does not reflect e4)
                    "eval_before": {"score_cp": 20, "depth": 10, "best_move_uci": "e2e4"},
                    "eval_after": {"score_cp": 20, "depth": 10, "best_move_uci": "e7e5"},
                }
            ],
        }
        response = self.client.post("/analyze/evidence/game", json=payload)
        self.assertEqual(response.status_code, 422)
        self.assertIn("FEN after mismatch", response.json()["detail"])

    def test_post_analyze_evidence_move_success(self) -> None:
        """Tests POST /analyze/evidence/move classifies single move from MoveEvidenceSchema."""
        evidence = self._sample_qh5_evidence()
        payload = {
            "schema_version": "1.0",
            "move_evidence": evidence.model_dump(),
            "player_level": "intermediate",
            "use_llm": False,
        }

        response = self.client.post("/analyze/evidence/move", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["san"], "Qh5")
        self.assertEqual(data["classification"], "BLUNDER")
        self.assertTrue(any(c["concept_id"] == "hanging_piece" for c in data["concepts_matched"]))
        self.assertFalse(data.get("rate_limited", False))

    @patch("backend.api.routes.analyze.get_explanation", return_value={"headline": "White hangs the queen", "because": "The knight takes the queen on h5.", "line": "Qh5 Nxh5", "lesson": "Check the opponent's captures."})
    def test_post_analyze_evidence_explain_llm_success(self, mock_llm: MagicMock) -> None:
        """Tests POST /analyze/evidence/explain produces LLM coaching on success."""
        evidence = self._sample_qh5_evidence()
        payload = {
            "schema_version": "1.0",
            "move_evidence": evidence.model_dump(),
            "player_level": "intermediate",
            "api_key": "test_key",
            "user_provider": "gemini",
        }

        response = self.client.post("/analyze/evidence/explain", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["explanation_source"], "llm")
        self.assertEqual(data["explanation"], "The knight takes the queen on h5.")
        self.assertEqual(data["lesson"], "Check the opponent's captures.")
        self.assertFalse(data.get("rate_limited", False))

    @patch("backend.api.routes.analyze.get_explanation", return_value={"headline": "White hangs the queen", "because": "The knight takes the queen on h5.", "line": "Qh5 Nxh5", "lesson": "Check the opponent's captures."})
    def test_post_analyze_evidence_explain_rate_limit_graceful_fallback(self, mock_llm: MagicMock) -> None:
        """Rate limit on /analyze/evidence/explain gracefully falls back to deterministic template with rate_limited=True."""
        evidence = self._sample_qh5_evidence()
        payload = {
            "schema_version": "1.0",
            "move_evidence": evidence.model_dump(),
            "player_level": "intermediate",
        }

        with patch("backend.api.routes.analyze.EXPLAIN_MAX_PER_HOUR", 1):
            # Request 1: successful
            res1 = self.client.post("/analyze/evidence/explain", json=payload)
            self.assertEqual(res1.status_code, 200)
            self.assertFalse(res1.json().get("rate_limited", False))

            # Request 2 (rate limit exceeded): returns 200 with template and rate_limited=True
            res2 = self.client.post("/analyze/evidence/explain", json=payload)
            self.assertEqual(res2.status_code, 200)
            data2 = res2.json()
            self.assertTrue(data2.get("rate_limited", False))
            self.assertEqual(data2["explanation_source"], "template")
            self.assertTrue(len(data2["explanation"]) > 0)
            self.assertTrue(len(data2["lesson"]) > 0)

    @patch("backend.api.routes.analyze.get_explanation", return_value=None)
    def test_post_analyze_evidence_explain_llm_failure_fallback(self, mock_llm: MagicMock) -> None:
        """When LLM returns None, endpoint falls back gracefully to template without failing."""
        evidence = self._sample_qh5_evidence()
        payload = {
            "schema_version": "1.0",
            "move_evidence": evidence.model_dump(),
            "player_level": "intermediate",
        }

        response = self.client.post("/analyze/evidence/explain", json=payload)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["explanation_source"], "template")
        self.assertFalse(data.get("rate_limited", False))
        self.assertTrue(len(data["explanation"]) > 0)
