from unittest.mock import patch

import chess
from fastapi.testclient import TestClient

from backend.evidence.adapter import from_move_evidence
from backend.api.main import app
from backend.models import MoveEvidenceSchema
from scripts.golden_report import cases


def evidence_case():
    case = next(case for case in cases() if case["id"] == "queen_hangs")
    board = chess.Board(case["fen_before"])
    move = chess.Move.from_uci(case["move_uci"])
    san = board.san(move)
    board.push(move)
    return {
        "index": 4, "turn": "w", "san": san, "uci": case["move_uci"],
        "fen_before": case["fen_before"], "fen_after": board.fen(),
        "history_uci": ["e2e4", "e7e5", "d1h5", "b8c6"], "player_rating": 800,
        "eval_before": {"score_cp": 10, "depth": 16, "pv": ["h5f3"],
                        "alt_lines": [{"score_cp": -800, "depth": 16, "pv": ["h5e5", "c6e5"]}],
                        "played_line": {"score_cp": -800, "depth": 16, "pv": ["h5e5", "c6e5"]}},
        "eval_after": {"score_cp": -800, "depth": 16, "pv": ["c6e5"]},
    }


def test_adapter_keeps_history_rating_and_played_line():
    data = evidence_case()
    evidence = MoveEvidenceSchema.model_validate(data)
    pack = from_move_evidence(evidence, "advanced")
    assert pack.player_level == "beginner"
    assert pack.history_uci == data["history_uci"]
    assert pack.before_lines[1].pv == ["h5e5", "c6e5"]
    assert pack.after_lines[0].pv == ["c6e5"]


def test_adapter_accepts_threat_and_bounds_legacy_pv():
    data = evidence_case()
    board = chess.Board(data["fen_before"])
    board.turn = not board.turn
    board.ep_square = None
    data["threat"] = {"fen": board.fen(), "line": {"cp": 100, "depth": 16, "pv": ["c6h4"]}}
    data["eval_before"]["pv"] = ["h5f3"] * 20
    pack = from_move_evidence(MoveEvidenceSchema.model_validate(data))
    assert len(pack.before_lines[0].pv) == 12
    assert pack.threat.fen == board.fen()
    assert pack.threat.line.pv == ["c6h4"]


def test_explanation_endpoints_share_verified_story():
    data = evidence_case()
    pack = from_move_evidence(MoveEvidenceSchema.model_validate(data), "beginner")
    from dataclasses import asdict
    legacy_pack = asdict(pack)
    for key in ("history_uci", "player_rating", "player_level"):
        legacy_pack.pop(key)
    for group in ("before_lines", "after_lines"):
        for line in legacy_pack[group]:
            line.pop("mate_verified", None)
            line.pop("pv_complete", None)
    with patch("backend.api.routes.analyze.get_explanation", return_value=None):
        client = TestClient(app)
        structured = client.post("/analyze/evidence/explain", json={"move_evidence": data, "classification_override": "BLUNDER"})
        legacy = client.post("/analyze/explain", json={"fen_before": data["fen_before"], "move": data["uci"],
                            "evidence_pack": legacy_pack, "classification_override": "BLUNDER"})
    assert structured.status_code == legacy.status_code == 200
    assert structured.json()["story_type"] == legacy.json()["story_type"] == "TACTICAL"
    for field in ("headline", "because", "line", "lesson"):
        assert structured.json()[field] == legacy.json()[field]
