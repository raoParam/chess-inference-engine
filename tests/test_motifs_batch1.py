"""Positive and negative checks for the first verified motif detectors."""

from dataclasses import replace

import chess

from backend.evidence.motifs.registry import run_all
from backend.evidence.types import EvidencePack, Line, Threat
from backend.evidence.verify import verify_pack
from scripts.golden_report import cases, verified_case


def golden(case_id):
    case = next(case for case in cases() if case["id"] == case_id)
    return verified_case(case)


def detected(verified, motif_id, line="played"):
    return [item for item in run_all(verified) if item.motif_id == motif_id and item.line == line]


def pack(fen, moves, best=None, threat=None):
    board = chess.Board(fen)
    assert board.is_valid()
    return verify_pack(EvidencePack(
        fen, moves[0], "fixture", 16,
        [Line(0, None, 16, best or moves)], [Line(0, None, 16, moves[1:])], threat,
    ))


def test_hanging_piece_positive():
    evidence = detected(golden("queen_hangs"), "hanging_piece")[0]
    assert evidence.squares[0] == "e5"
    assert evidence.impact.material_swing == -8


def test_hanging_piece_negative_defended_recapture():
    position = "4k3/8/8/4p3/3P4/8/8/4K3 w - - 0 1"
    # Use a defended pawn capture and legal recapture instead of calling it hanging.
    verified = pack(position, ["d4e5"])
    assert not detected(verified, "hanging_piece")
    defended = pack("4k3/8/2p5/3p4/4P3/8/8/3QK3 w - - 0 1", ["d1d5", "c6d5", "e4d5"])
    assert not detected(defended, "hanging_piece")


def test_bad_exchange_positive():
    assert detected(golden("queen_hangs"), "bad_exchange")


def test_losing_capture_records_prior_defender():
    from backend.evidence.judge import build_story
    from backend.explanation.compose import compose_from_story

    verified = golden("queen_hangs")
    fact = "The knight on c6 guards e5."
    for detector in ("hanging_piece", "bad_exchange"):
        evidence = detected(verified, detector)[0]
        assert evidence.roles["prior_defender"] == {"piece": "knight", "square": "c6"}
        assert fact in evidence.works_because
        assert "pawn" in evidence.pieces
    result = compose_from_story(build_story(verified, "BLUNDER"))
    assert fact.rstrip(".") in result["because"]
    assert result["lesson"] == "Before you grab a pawn, check what is guarding it."


def test_bad_exchange_negative_equal_capture():
    verified = pack("4k3/8/2p5/3p4/4P3/8/8/4K3 w - - 0 1", ["e4d5", "c6d5"])
    assert not detected(verified, "bad_exchange")


def test_missed_capture_positive():
    assert detected(golden("missed_free_piece"), "missed_capture", "best")


def test_missed_capture_negative_best_played():
    assert not detected(golden("royal_fork_played"), "missed_capture", "best")


def test_fork_positive_royal_fork():
    evidence = detected(golden("royal_fork_played"), "fork")[0]
    assert evidence.roles["kind"] == "royal"
    assert {"e8", "a6"} <= set(evidence.squares)
    assert evidence.impact.material_swing == 9


def test_fork_positive_family_fork():
    evidence = detected(pack("r3k3/8/q7/3N4/8/8/8/4K3 w - - 0 1",
                             ["d5c7", "e8d7", "c7a6", "a8a6"]), "fork")[0]
    assert evidence.roles["kind"] == "family"
    assert {"a6", "a8", "e8"} <= set(evidence.squares)


def test_fork_negative_no_material_win():
    original = golden("royal_fork_played").pack
    shortened = replace(original, after_lines=[Line(320, None, 16, ["e8d7"])])
    assert not detected(verify_pack(shortened), "fork")


def test_fork_negative_capturable_forker():
    # A knight on c7 forks king and queen, but the black rook on c8 can take it.
    verified = pack("2r1k3/8/q7/3N4/8/8/8/4K3 w - - 0 1", ["d5c7", "e8d7", "c7a6"])
    assert not detected(verified, "fork")


def test_pin_positive_absolute_immobilised():
    evidence = detected(pack("4k3/4n3/8/8/8/8/8/3R2K1 w - - 0 1", ["d1e1"]), "pin")[0]
    assert evidence.roles == {"pinner": "e1", "pinned": "e7", "behind": "e8", "absolute": True, "won_material": False}


def test_pin_positive_relative_immobilised():
    evidence = detected(pack("6k1/8/8/8/3q4/B1n5/8/7K w - - 0 1", ["a3b2"]), "pin")[0]
    assert evidence.roles["absolute"] is False


def test_pin_negative_piece_can_move_along_pin():
    assert not detected(pack("4k3/4r3/8/8/8/8/8/3R2K1 w - - 0 1", ["d1e1"]), "pin")


def test_mate_against_positive():
    assert detected(golden("legal_mate_allowed"), "mate_against")[0].impact.mate_in == -2


def test_mate_against_negative_cp_only():
    original = golden("quiet_develop").pack
    assert not detected(verify_pack(replace(original, after_lines=[Line(-10000, None, 16, ["b8c6"])])), "mate_against")


def test_mate_played_positive():
    assert detected(golden("back_rank_played"), "mate_played")[0].impact.mate_in == 1


def test_mate_played_negative_no_mate():
    assert not detected(golden("quiet_develop"), "mate_played")


def test_missed_mate_positive():
    position = golden("back_rank_played").pack.fen_before
    assert detected(pack(position, ["a1b1"], best=["a1a8"]), "missed_mate", "best")


def test_missed_mate_negative_mate_played():
    assert not detected(golden("back_rank_played"), "missed_mate", "best")


def test_threat_mate_and_low_confidence():
    fen = "r5k1/8/8/8/8/8/5PPP/6K1 w - - 0 1"
    root = chess.Board(fen)
    root.push(chess.Move.null())
    verified = pack(fen, ["h2h3"], threat=Threat(root.fen(), Line(None, -1, 16, ["a8a1", "a1a2"])))
    evidence = detected(verified, "mate_against", "threat")[0]
    assert evidence.certainty < 1.0
    assert evidence.impact.mate_in == -1


def test_unrelated_threat_position_does_not_fire():
    fen = "r5k1/8/8/8/8/8/5PPP/6K1 w - - 0 1"
    unrelated = "r5k1/7p/8/8/8/8/5PPP/6K1 b - - 0 1"
    verified = pack(fen, ["h2h3"], threat=Threat(unrelated, Line(None, -1, 16, ["a8a1"])))
    assert not detected(verified, "mate_against", "threat")


def test_quiet_and_unexplained_golden_cases_fire_nothing():
    assert not run_all(golden("quiet_develop"))
    assert not run_all(golden("unexplained_swing"))
