"""Legal timeline and exchange-value tests."""

import json
from pathlib import Path

import chess
import pytest

from backend.evidence.timeline import material_swing, quiet_end, replay, see

CASES = {
    item["id"]: item
    for row in (Path(__file__).parent / "golden" / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    if (item := json.loads(row))
}


def played(case_id: str):
    case = CASES[case_id]
    moves = [case["move_uci"], *case["after_lines"][0]["pv"]]
    return replay(case["fen_before"], moves)


def test_queen_hangs_material_swing():
    case = CASES["queen_hangs"]
    timeline = played("queen_hangs")
    assert timeline.material_swing == -8
    assert material_swing(case["fen_before"], ["h5e5", "c6e5"]) == -8
    assert timeline.quiet_end_index == quiet_end(timeline) == 2
    assert [ply.captured for ply in timeline.plies] == ["pawn", "queen"]
    assert [ply.material_after for ply in timeline.plies] == [1, -8]
    assert [ply.side for ply in timeline.plies] == ["white", "black"]
    assert timeline.plies[0].is_check


def test_legal_mate_king_reply_is_forced_and_final_ply_is_mate():
    timeline = played("legal_mate_allowed")
    assert [ply.san for ply in timeline.plies] == ["Bxd1", "Bxf7+", "Ke7", "Nd5#"]
    king = timeline.plies[2]
    assert king.piece == "king"
    assert king.forced and king.legal_replies == 1
    assert timeline.plies[-1].is_mate and timeline.plies[-1].is_check
    assert chess.Board(timeline.plies[-1].fen_after).is_checkmate()


def test_quiet_end_uses_last_capture_or_two_plies():
    timeline = replay(chess.STARTING_FEN, ["e2e4", "d7d5", "e4d5", "g8f6"])
    assert timeline.quiet_end_index == 3
    assert timeline.material_swing == 1
    quiet = replay(chess.STARTING_FEN, ["e2e4", "e7e5", "g1f3"])
    assert quiet.quiet_end_index == 2
    assert quiet.material_swing == 0
    assert replay(chess.STARTING_FEN, []).quiet_end_index == 0
    assert len(replay(chess.STARTING_FEN, ["e2e4", "e7e5"], max_plies=1).plies) == 1
    with pytest.raises(ValueError, match="Illegal continuation"):
        replay(chess.STARTING_FEN, ["e2e5"])


def test_see_hanging_queen_and_defended_pawn():
    case = CASES["queen_hangs"]
    hanging = chess.Board(case["fen_before"])
    hanging.push_uci(case["move_uci"])
    assert see(hanging, chess.E5, chess.BLACK) == 9
    defended = chess.Board("4k3/8/2p5/3p4/8/8/8/3QK3 w - - 0 1")
    assert defended.is_valid()
    assert see(defended, chess.D5, chess.WHITE) == -8
    assert see(defended, chess.A5, chess.WHITE) == 0


def test_see_reopens_rays_and_excludes_illegal_pinned_capture():
    xray = chess.Board("3qk3/8/8/3p4/8/8/3R4/3RK3 w - - 0 1")
    assert xray.is_valid()
    assert see(xray, chess.D5, chess.WHITE) == 1
    pinned = chess.Board("4k3/4n3/8/3P4/8/8/8/4R1K1 b - - 0 1")
    assert pinned.is_valid()
    assert pinned.is_pinned(chess.BLACK, chess.E7)
    assert see(pinned, chess.D5, chess.BLACK) == 0


def test_en_passant_material_and_see():
    board = chess.Board()
    for san in ("e4", "a6", "e5", "d5"):
        board.push_san(san)
    timeline = replay(board.fen(), ["e5d6"])
    assert timeline.plies[0].captured == "pawn"
    assert timeline.material_swing == 1
    assert see(board, chess.D6, chess.WHITE) == 0  # The e7 pawn can recapture.
