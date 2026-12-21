"""Countermeasure availability and the result of one-ply static verification."""

import chess

from backend.evidence.motifs.base import material_defence, material_phrase, responses
from backend.evidence.motifs.registry import run_all
from scripts.golden_report import cases, verified_case
from tests.test_motifs_batch1 import detected, golden


def test_royal_fork_king_moves_exist_but_all_lose_queen():
    verified = golden("royal_fork_played")
    fork = detected(verified, "fork")[0]
    option = next(item for item in fork.countermeasures if item.name == "move a target")
    assert option.available is True
    assert option.effective is False
    board = chess.Board(verified.pack.fen_before)
    board.push_uci("d5c7")
    check = material_defence(board, [chess.A6, chess.E8])
    replies = list(board.legal_moves)
    assert replies
    for move in replies:
        position = board.copy()
        position.push(move)
        assert check(position, move) is False
    assert f"{len(replies)} ineffective" in option.detail


def test_capturable_forker_has_effective_reply_and_all_moves_are_checked():
    board = chess.Board("2r1k3/8/q7/3N4/8/8/8/4K3 w - - 0 1")
    board.push_uci("d5c7")
    evaluate = material_defence(board, [chess.A6, chess.E8])
    checked = []

    def track(position, move):
        checked.append(move)
        return evaluate(position, move)

    option = responses(board, "any defence", lambda _move: True, track)
    assert len(checked) == board.legal_moves.count()
    assert option.available is True
    assert option.effective is True
    capture = responses(board, "capture forker", lambda move: move.to_square == chess.C7, evaluate)
    assert capture.available and capture.effective


def test_counter_check_with_unresolved_material_threat_is_unknown():
    board = chess.Board("5r1k/8/q7/8/8/8/8/R5K1 b - - 0 1")
    move = chess.Move.from_uci("f8f1")
    assert board.is_valid() and move in board.legal_moves
    option = responses(board, "counter-check", lambda candidate: candidate == move,
                       material_defence(board, [chess.A6]))
    assert option.available is True
    assert option.effective is None


def test_only_move_defence_effectiveness_is_checked_before_mate():
    mate = detected(golden("only_move_defence"), "mate_against")[0]
    option = next(item for item in mate.countermeasures if item.name == "prevent mate in one")
    assert option.available is True and option.effective is True
    assert "Ke7 (effective)" in option.detail
    assert "Kf8 (ineffective)" in option.detail


def test_legal_mate_forced_king_reply_cannot_prevent_mate():
    mate = detected(golden("legal_mate_allowed"), "mate_against")[0]
    option = next(item for item in mate.countermeasures if item.name == "prevent mate in one")
    assert option.available is True and option.effective is False
    assert "Ke7 (ineffective)" in option.detail
    assert all(item.effective is False for item in mate.countermeasures if not item.available)


def test_material_phrase_uses_piece_names_and_points():
    assert material_phrase(9, ["queen"]) == "the queen (9 points)"
    assert material_phrase(1, ["pawn"]) == "the pawn (1 point)"
    assert material_phrase(-8) == "-8 points"
    assert material_phrase(6, ["knight", "bishop"]) == "a knight and a bishop (6 points)"
    assert material_phrase(8, ["queen"]) == "8 points"


def test_golden_motif_facts_use_points_and_real_detector_ids():
    fixtures = cases()
    assert next(case for case in fixtures if case["id"] == "queen_hangs")["expect"]["motif_ids"] == ["hanging_piece"]
    for case in fixtures:
        for finding in run_all(verified_case(case)):
            assert "pawns of material" not in finding.fact
            assert all("pawns of material" not in text for text in finding.works_because)
            assert all(item.effective is False for item in finding.countermeasures if not item.available)
