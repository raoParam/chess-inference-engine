"""Verified attacking motifs, line notes, and the opt-in explanation trace."""
from dataclasses import replace
from unittest.mock import patch

import chess
import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routes.analyze import _EXPLAIN_RATE_LIMIT
from backend.evidence.annotate import annotate_line
from backend.evidence.debug import build_debug
from backend.evidence.judge import build_story
from backend.evidence.ledger import build_ledger
from backend.evidence.motifs.registry import run_all
from backend.evidence.static.effects import describe_move_effects
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_story
from backend.explanation.guard import guard
from scripts.golden_report import cases, verified_case


def fried_liver():
    return verified_case(next(case for case in cases() if case["id"] == "fried_liver_allowed"))


def with_reply(verified, moves):
    return verify_pack(replace(verified.pack, after_lines=[replace(verified.pack.after_lines[0], pv=moves)]))


def ids(verified):
    return {item.motif_id for item in run_all(verified)}


@pytest.mark.parametrize("motif", ["forcing_attack", "sacrificial_fork", "exposed_king"])
def test_attack_motifs_positive(motif):
    assert motif in ids(fried_liver())


@pytest.mark.parametrize("motif", ["forcing_attack", "sacrificial_fork", "exposed_king"])
def test_attack_motifs_negative(motif):
    # Black recaptures the pawn and White develops instead of sacrificing.
    assert motif not in ids(with_reply(fried_liver(), ["b1c3", "c6e7"]))


@pytest.mark.parametrize("move,expected", [("d5d6", True), ("c2b2", False)])
def test_weak_pawn_by_see(move, expected):
    board = chess.Board("6bk/8/8/3Pn3/2P5/8/2Q5/K7 w - - 0 1")
    verified = verify_pack(EvidencePack(board.fen(), move, "test", 16,
                                       [Line(0, None, 16, ["c2b2"])],
                                       [Line(-100, None, 16, ["e5c4"])]))
    findings = [item for item in run_all(verified) if item.motif_id == "weak_pawn_by_see"]
    assert bool(findings) == expected
    if findings:
        assert "knight and the bishop" in findings[0].fact
        assert "defended only by the queen" in findings[0].fact


@pytest.mark.parametrize("move,expected", [("g3g4", True), ("f2f3", False)])
def test_opens_line_to_own_king(move, expected):
    before = chess.Board("6k1/8/8/4b3/8/6P1/5P1P/6K1 w - - 0 1")
    after = before.copy()
    after.push_uci(move)
    effects = describe_move_effects(build_ledger(before), build_ledger(after), move)
    opened = [effect for effect in effects if effect.effect_id == "opens_line_to_own_king"]
    assert bool(opened) == expected
    if opened:
        assert opened[0].weight < 0
        assert "opens_diagonal_toward_king" in annotate_line(before.fen(), [move])[0].tags


def test_fried_liver_tags_story_and_guard():
    verified = fried_liver()
    story = build_story(verified, "MISTAKE")
    assert story.type == "TACTICAL"
    assert story.main.motif_id in {"forcing_attack", "sacrificial_fork"}
    assert story.main.certainty == .8
    assert story.named_line == "Fried Liver Attack"
    notes = {note.san: note.tags for note in story.key_line}
    assert notes["Nxf7"]["capture"] == "pawn"
    assert notes["Nxf7"]["sacrifice"] == "knight"
    assert {target["piece"] for target in notes["Nxf7"]["double_attack"]} == {"queen", "rook"}
    assert notes["Kxf7"]["king_displaced"]
    assert "forced" not in notes["Kxf7"]
    assert notes["Qf3+"]["check"] and notes["Ke6"]["king_displaced"]
    result = compose_from_story(story)
    assert all(san in result["because"] for san in ("Nxf7", "Qf3+", "Fried Liver Attack"))
    assert guard(result, story, check_copy=False)
    assert not guard(dict(result, because=result["because"] + " Qh5."), story, check_copy=False)
    assert not guard(dict(result, because=result["because"] + " a8."), story, check_copy=False)
    assert not guard(dict(result, because=result["because"].replace("Kxf7", "Kxf7 is forced")), story, check_copy=False)
    assert not guard(dict(result, because=result["because"].replace("Qf3+", "the attack")), story, check_copy=False)


def test_annotator_forced_and_mate():
    fixture = next(case for case in cases() if case["id"] == "legal_mate_allowed")
    verified = verified_case(fixture)
    notes = annotate_line(verified.pack.fen_before, verified.played_line)
    assert notes[-1].tags["mate"]
    assert notes[-2].tags["forced"]
    assert all("mate" not in note.tags for note in notes[:-1])


def test_unexplained_uses_verified_reply():
    fixture = next(case for case in cases() if case["id"] == "a3_delays_development")
    story = build_story(verified_case(fixture))
    assert story.type == "UNEXPLAINED"
    assert story.ep_loss >= .05
    assert story.proof_line_san == ["a3", "Nc6"]
    assert "Nc6" in compose_from_story(story)["because"]


def test_debug_endpoint_includes_trace_and_redacts_key():
    verified = fried_liver()
    pack = verified.pack
    root = chess.Board(pack.fen_before)
    after = root.copy()
    after.push_uci(pack.move_uci)
    def position(line):
        return {"score_cp": line.cp, "depth": line.depth, "pv": line.pv}
    data = {"move_evidence": {
        "index": len(pack.history_uci), "turn": "b", "san": "Nxd5", "uci": pack.move_uci,
        "fen_before": root.fen(), "fen_after": after.fen(), "history_uci": pack.history_uci,
        "eval_before": position(pack.before_lines[0]), "eval_after": position(pack.after_lines[0]),
    }, "classification_override": "MISTAKE", "api_key": "fake-secret-key"}
    _EXPLAIN_RATE_LIMIT.clear()
    client = TestClient(app)
    with patch("backend.api.routes.analyze.get_explanation", return_value="invalid fake-secret-key"):
        response = client.post("/analyze/evidence/explain", json={**data, "debug": True})
        normal = client.post("/analyze/evidence/explain", json=data)
    assert response.status_code == normal.status_code == 200
    debug = response.json()["debug"]
    assert not normal.json().get("debug")
    assert debug["story"]["named_line"] == "Fried Liver Attack"
    assert debug["verified_pack"]["after_lines"][0]["san"][0] == "Nxf7"
    assert debug["timelines"]["reply"]["plies"][2]["is_check"]
    assert debug["ledger"]["before"]["black"]["king_zone"]["castling_rights"]["kingside"]
    assert any(item["motif_id"] == "forcing_attack" for item in debug["motifs"]["fired"])
    assert any("forker capturable" in item["failed_condition"] for item in debug["motifs"]["rejected"])
    assert debug["static_effects"] and debug["router"]
    assert debug["prompt"] and debug["raw_llm_output"] and not debug["guard"]["passed"]
    assert "fake-secret-key" not in response.text


def test_pin_created_and_open_file_tags():
    pinned = chess.Board("4k3/4n3/8/8/8/8/8/R5K1 w - - 0 1")
    note = annotate_line(pinned.fen(), ["a1e1"])[0]
    assert {"pinner": "e1", "pinned": "e7", "behind": "e8"} in note.tags["pin_created"]
    assert "pin_created" not in annotate_line(pinned.fen(), ["a1a2"])[0].tags
    shield = chess.Board("5r1k/8/8/6p1/5P2/8/8/4K3 w - - 0 1")
    note = annotate_line(shield.fen(), ["f4g5"])[0]
    assert any(ray["slider"] == "f8" and ray["target"] == "f1" for ray in note.tags["opens_file_toward_king"])
    assert "opens_file_toward_king" not in annotate_line(shield.fen(), ["f4f5"])[0].tags
