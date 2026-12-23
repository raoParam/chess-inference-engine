"""Verification checks on the independent golden positions."""

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import chess
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.api.main import app
from backend.api.routes.analyze import _EXPLAIN_CACHE, _EXPLAIN_RATE_LIMIT
from backend.evidence.pack import EvidencePackSchema
from backend.evidence.types import Line, Threat
from backend.evidence.verify import verify_pack

CASES = {
    case["id"]: case
    for row in (Path(__file__).parent / "golden" / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    if (case := json.loads(row))
}


def payload(case_id: str) -> dict:
    case = CASES[case_id]
    return deepcopy({
        key: case[key]
        for key in ("fen_before", "move_uci", "before_lines", "after_lines", "threat")
    }) | {"engine": "fixture", "depth_reached": 16}


def pack(case_id: str):
    return EvidencePackSchema.model_validate(payload(case_id)).to_pack()


def test_illegal_root_and_played_move_rejected():
    original = pack("quiet_develop")
    with pytest.raises(ValueError, match="Invalid FEN"):
        verify_pack(replace(original, fen_before="8/8/8/8/8/8/8/8 w - - 0 1"))
    with pytest.raises(ValueError, match="Illegal played move"):
        verify_pack(replace(original, move_uci="e2e5"))


def test_illegal_pv_truncated_at_first_bad_ply():
    original = pack("quiet_develop")
    modified = replace(original, after_lines=[Line(35, None, 16, ["b8c6", "e2e5", "f1c4"])])
    result = verify_pack(modified)
    assert result.reply_line == ["b8c6"]
    assert result.played_line == ["g1f3", "b8c6"]
    assert "illegal_pv:after_lines[0]:1" in result.warnings
    assert result.confidence < 1
    assert len(modified.after_lines[0].pv) == 3


def test_illegal_threat_pv_truncated():
    original = pack("quiet_develop")
    threat_board = chess.Board(original.fen_before)
    threat_board.push(chess.Move.null())
    result = verify_pack(replace(original, threat=Threat(threat_board.fen(), Line(0, None, 16, ["b8c6", "e2e5"]))))
    assert result.pack.threat.line.pv == ["b8c6"]
    assert "illegal_pv:threat:1" in result.warnings


def test_best_and_played_lines_come_from_correct_roots():
    original = pack("queen_hangs")
    result = verify_pack(original)
    assert result.best_line == original.before_lines[0].pv
    assert result.best_line[0] == "h5f3"
    assert result.played_line == ["h5e5", "c6e5"]
    assert result.reply_line == ["c6e5"]


def test_verified_mate_and_wrong_distance_or_winner():
    original = pack("legal_mate_allowed")
    assert verify_pack(original).pack.after_lines[0].mate == 2
    for claim in (1, -2):
        wrong = replace(original.after_lines[0], mate=claim)
        result = verify_pack(replace(original, after_lines=[wrong]))
        assert result.pack.after_lines[0].mate is None
        assert "mate_unverified:after_lines[0]" in result.warnings
    quiet = pack("quiet_develop")
    result = verify_pack(replace(quiet, before_lines=[Line(None, 1, 16, ["g1f3"])]))
    assert result.pack.before_lines[0].mate is None


def test_verified_mate_overrides_material_conflict():
    original = pack("legal_mate_allowed")
    result = verify_pack(original)
    assert result.warnings == []
    assert result.confidence == 1.0
    mate_line_with_cp = replace(original.after_lines[0], cp=900)
    result = verify_pack(replace(original, after_lines=[mate_line_with_cp]))
    assert result.warnings == []
    assert result.confidence == 1.0


def test_material_cp_conflict_lowers_confidence():
    original = pack("queen_hangs")
    accurate = verify_pack(original)
    misleading = verify_pack(replace(original, after_lines=[Line(500, None, 16, ["c6e5"])]))
    assert "eval_conflict" not in accurate.warnings
    assert "eval_conflict" not in misleading.warnings
    assert misleading.notes == ["compensation"]
    assert misleading.confidence == accurate.confidence


def test_depth_floor_for_pack_and_individual_line():
    original = pack("quiet_develop")
    assert "shallow" in verify_pack(replace(original, depth_reached=9)).warnings
    shallow = replace(original.before_lines[0], depth=9)
    assert "shallow" in verify_pack(replace(original, before_lines=[shallow])).warnings
    assert verify_pack(original).confidence == 1


def test_bounds_enforced_and_cp_clamped():
    original = pack("quiet_develop")
    overlong = replace(original.before_lines[0], cp=50_000, pv=["g1f3"] * 13)
    verified = verify_pack(replace(original, before_lines=[overlong] * 4, after_lines=original.after_lines * 3))
    assert len(verified.pack.before_lines) == 3
    assert len(verified.pack.after_lines) == 2
    assert verified.pack.before_lines[0].cp == 10_000
    assert len(verified.pack.before_lines[0].pv) <= 12
    assert "line_limit" in verified.warnings
    invalid = payload("quiet_develop")
    invalid["before_lines"] *= 4
    with pytest.raises(ValidationError):
        EvidencePackSchema.model_validate(invalid)
    invalid = payload("quiet_develop")
    invalid["before_lines"][0]["pv"] = ["g1f3"] * 13
    with pytest.raises(ValidationError):
        EvidencePackSchema.model_validate(invalid)
    valid = payload("quiet_develop")
    valid["before_lines"][0]["cp"] = -50_000
    assert EvidencePackSchema.model_validate(valid).before_lines[0].cp == -10_000


def test_explain_endpoint_uses_verified_pack_and_rejects_mismatch():
    request_pack = payload("queen_hangs")
    request_pack["after_lines"][0]["pv"].append("e2e5")
    body = {
        "fen_before": request_pack["fen_before"],
        "move": request_pack["move_uci"],
        "eval_before": 12,
        "eval_after": 12,
        "evidence_pack": request_pack,
    }
    _EXPLAIN_CACHE.clear()
    _EXPLAIN_RATE_LIMIT.clear()
    with patch("backend.api.routes.analyze.get_explanation", return_value={"explanation": "Queen capture.", "lesson": "Check captures."}):
        client = TestClient(app)
        response = client.post("/analyze/explain", json=body)
        assert response.status_code == 200
        data = response.json()
        assert data["eval_before"] == 0.1
        assert data["eval_after"] == -8
        assert data["continuation"] == ["h5f3"]
        assert data["analysis_degraded"] is True
        assert client.post("/analyze/explain", json={**body, "move": "h5f3"}).status_code == 422
    _EXPLAIN_CACHE.clear()
    _EXPLAIN_RATE_LIMIT.clear()
