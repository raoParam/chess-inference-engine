import chess
import pytest

from backend.evidence.ledger import build_ledger
from backend.evidence.static.effects import describe_move_effects
from backend.evidence.judge import build_story
from scripts.golden_report import cases, verified_case


def effects(moves, san):
    board = chess.Board()
    for token in moves:
        board.push_san(token)
    before = build_ledger(board)
    move = board.parse_san(san)
    board.push(move)
    return describe_move_effects(before, build_ledger(board), move)


def test_development_and_profitable_attack():
    found = {effect.effect_id: effect for effect in effects(["e4", "e5"], "Nf3")}
    assert {"develops_piece", "attacks_piece_or_pawn"} <= found.keys()
    assert found["develops_piece"].squares == ["g1", "f3"]
    assert "undefended e5 pawn" in found["attacks_piece_or_pawn"].fact


def test_defended_unprofitable_attack_is_excluded():
    found = effects(["e4", "e5", "Nf3", "Nc6"], "Bc4")
    assert not any(effect.effect_id == "attacks_piece_or_pawn" for effect in found)
    pressure = next(effect for effect in found if effect.effect_id == "pressure_on_weak_pawn")
    assert "f7 pawn, which only the king defends" in pressure.fact
    assert any(effect.effect_id == "activates_piece" for effect in found)
    assert not any(effect.effect_id == "pressure_on_weak_pawn" for effect in effects(["e4", "e5"], "Nf3"))


@pytest.mark.parametrize("grade", ["BEST", "GOOD", "EXCELLENT", "BOOK"])
def test_positive_grades_use_effects(grade):
    case = next(case for case in cases() if case["id"] == "nf3_attacks_e5")
    story = build_story(verified_case(case), grade)
    assert story.type == "STATIC"
    assert story.main.hedge is False
    assert story.main.fact_kind == "verified"


def test_center_and_open_line():
    found = {effect.effect_id for effect in effects([], "e4")}
    assert {"takes_center_square", "opens_line_for_bishop_or_rook"} <= found


def test_unmatched_ledgers_rejected():
    board = chess.Board()
    snapshot = build_ledger(board)
    with pytest.raises(ValueError):
        describe_move_effects(snapshot, snapshot, "e4")
