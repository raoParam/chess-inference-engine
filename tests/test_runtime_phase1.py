"""Focused regression tests for Phase 1 runtime integration fixes."""

from __future__ import annotations

import chess
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.models import EngineCandidateLineSchema, PositionEvalEvidenceSchema
from backend.services.scoring import position_eval_to_stockfish_result


def test_position_eval_to_stockfish_result_handles_engine_candidate_lines():
    """Regression: alt_lines uses EngineCandidateLineSchema (score_cp/mate_in), not cp/mate."""
    board = chess.Board()
    pos = PositionEvalEvidenceSchema(
        score_cp=35,
        mate_in=None,
        depth=14,
        best_move_uci="e2e4",
        pv=["e2e4", "e7e5"],
        alt_lines=[
            EngineCandidateLineSchema(
                multipv=2,
                score_cp=20,
                mate_in=None,
                depth=14,
                best_move_uci="d2d4",
                pv=["d2d4", "d7d5"],
            )
        ],
    )
    sf = position_eval_to_stockfish_result(pos, board)
    assert sf.eval == 0.35
    assert sf.best_move == "e4"
    assert sf.alt_evals == [0.2]
    assert sf.candidate_evals["d2d4"] == 0.2


def test_post_analyze_evidence_game_with_alt_lines_returns_200():
    """Full-game evidence payload with EngineCandidateLineSchema alt_lines must return 200."""
    b0 = chess.Board()
    m0 = chess.Move.from_uci("e2e4")
    b1 = b0.copy()
    b1.push(m0)
    payload = {
        "schema_version": "1.0",
        "client_engine": {"name": "stockfish", "version": "lite"},
        "game_metadata": {"source": "test"},
        "moves": [
            {
                "index": 0,
                "turn": "w",
                "san": "e4",
                "uci": "e2e4",
                "fen_before": b0.fen(),
                "fen_after": b1.fen(),
                "stage": 1,
                "eval_before": {
                    "score_cp": 35,
                    "mate_in": None,
                    "depth": 14,
                    "best_move_uci": "e2e4",
                    "pv": ["e2e4", "e7e5"],
                    "alt_lines": [
                        {
                            "multipv": 2,
                            "score_cp": 20,
                            "mate_in": None,
                            "depth": 14,
                            "best_move_uci": "d2d4",
                            "pv": ["d2d4", "d7d5"],
                        }
                    ],
                },
                "eval_after": {
                    "score_cp": 35,
                    "mate_in": None,
                    "depth": 14,
                    "best_move_uci": "e7e5",
                    "pv": ["e7e5"],
                    "alt_lines": [],
                },
            }
        ],
    }
    client = TestClient(app)
    resp = client.post("/analyze/evidence/game", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data["moves"]) == 1
    assert data["moves"][0]["san"] == "e4"
