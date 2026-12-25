"""Deterministic regression tests for fundamental tactical reasoning reliability."""

import chess

from backend.evidence.judge import build_story
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_plan


def _fen_after_moves(sans: list[str]) -> str:
    board = chess.Board()
    for san in sans:
        board.push_san(san)
    return board.fen()


def test_screenshot_regression_qh5_nc3_detects_hanging_queen():
    """1.e4 e5 2.Qh5 Nf6 3.Nc3?? must report the hanging queen via Nxh5, NOT missed Qxe5+."""
    fen = _fen_after_moves(["e4", "e5", "Qh5", "Nf6"])
    pack = EvidencePack(
        fen,
        "b1c3",
        "client",
        14,
        [Line(20, None, 14, ["h5e5", "f8e7", "e5g5", "e8g8"])],
        [Line(-900, None, 14, ["f6h5", "g1f3", "b8c6", "f1c4"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    composed = compose_from_plan(story.coaching_plan)

    assert story.classification == "BLUNDER"
    assert story.type == "TACTICAL"
    assert story.main is not None
    assert story.main.motif_id == "hanging_piece"
    assert story.main.line == "played"
    assert story.main.roles.get("ignored_threat") is True
    assert story.main.roles.get("hanging") == "h5"
    assert story.main.roles.get("attacker") == "f6"

    assert story.coaching_plan is not None
    assert story.coaching_plan.primary_claim is not None
    assert story.coaching_plan.primary_claim.kind == "hanging_piece"
    assert "queen" in composed["headline"].lower()
    assert "missed capture" not in composed["headline"].lower()
    assert "nxh5" in composed["because"].lower()
    assert "ignore" in composed["because"].lower()
    assert "Nc3 Nxh5" in composed["line"]
    assert "pawn" not in composed["lesson"].lower()


def test_shallow_after_pv_preserved_when_root_matching_line_is_one_ply():
    """A 1-move root matching line must not destroy a valid after-move reply PV (Nxh5)."""
    fen = _fen_after_moves(["e4", "e5", "Qh5", "Nf6"])
    pack = EvidencePack(
        fen,
        "b1c3",
        "client",
        14,
        [
            Line(20, None, 14, ["h5e5", "f8e7", "e5g5", "e8g8"]),
            Line(-900, None, 14, ["b1c3"]),
        ],
        [Line(-900, None, 10, ["f6h5", "g1f3"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)

    assert verified.reply_line[:1] == ["f6h5"]
    assert "missing_reply_pv" not in verified.warnings
    assert story.main is not None
    assert story.main.motif_id == "hanging_piece"
    assert story.coaching_plan is not None
    assert "queen" in story.coaching_plan.tactic_headline.lower()


def test_empty_after_pv_reports_missing_reply_pv_warning():
    """Missing reply evidence must be explicitly surfaced as missing_reply_pv."""
    fen = _fen_after_moves(["e4", "e5", "Qh5", "Nf6"])
    pack = EvidencePack(
        fen,
        "b1c3",
        "client",
        14,
        [Line(20, None, 14, ["h5e5", "f8e7", "e5g5", "e8g8"])],
        [Line(-900, None, 14, [])],
    )
    verified = verify_pack(pack)
    assert "missing_reply_pv" in verified.warnings


def test_ignored_attack_on_rook_outranks_missed_pawn_capture():
    """Leaving a rook hanging (-5) must outrank missing a pawn capture (+1) on large EP loss."""
    # Legal position: White rook on e4 attacked by Black knight on c5; White plays a3??
    # ignoring the rook threat while Black also has a pawn on g7.
    fen = "6k1/6p1/8/2n5/4R3/8/PPPP1PPP/6K1 w - - 0 1"
    board = chess.Board(fen)
    assert board.is_valid()
    assert chess.Move.from_uci("e4g4") in board.legal_moves
    pack = EvidencePack(
        fen,
        "a2a3",
        "client",
        14,
        [Line(250, None, 14, ["e4g4", "c5e6", "a2a3"])],
        [Line(-350, None, 14, ["c5e4", "f2f3", "e4d6"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)

    assert story.main is not None
    assert story.main.motif_id == "hanging_piece"
    assert story.main.line == "played"
    assert story.main.pieces[0] == "rook"


def test_checkmate_reply_not_mislabeled_as_hanging_piece():
    """A move allowing immediate checkmate (Qxf7#) must report mate, not hanging pawn."""
    fen = _fen_after_moves(["e4", "e5", "Qh5", "Nc6", "Bc4"])
    pack = EvidencePack(
        fen,
        "g8f6",
        "client",
        14,
        [Line(30, None, 14, ["g7g6", "h5f3", "g8f6"])],
        [Line(None, 1, 14, ["h5f7"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)

    assert story.main is not None
    assert getattr(story.main, "motif_id", None) != "hanging_piece"
    assert story.main.impact.mate_in is not None


def test_equal_trade_not_mislabeled_as_hanging_piece():
    """Taking a defended equal-value piece (Bxd6 cxd6) must not be flagged as hanging."""
    fen = "4k3/8/3b4/8/1B6/8/8/4K3 w - - 0 1"
    board = chess.Board(fen)
    board.set_piece_at(chess.C7, chess.Piece(chess.PAWN, chess.BLACK))
    pack = EvidencePack(
        board.fen(),
        "b4d6",
        "client",
        14,
        [Line(0, None, 14, ["b4d6", "c7d6"])],
        [Line(0, None, 14, ["c7d6"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)

    assert story.main is None or getattr(story.main, "motif_id", None) != "hanging_piece"


def test_allowing_checkmate_from_losing_position_is_blunder_not_inaccuracy():
    """Suite A regression (A1_0067): turning a non-mated losing position into M1 is BLUNDER."""
    fen = "4r1k1/1p2R1p1/p2p2Pp/P1pP4/5q2/1R3p2/1P1Q3P/5B1K b - - 0 34"
    pack = EvidencePack(
        fen,
        "f4d2",
        "client",
        10,
        [Line(633, None, 10, ["f4f8", "e7e8", "f8e8"])],
        [Line(None, 1, 10, ["e7e8"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    composed = compose_from_plan(story.coaching_plan)

    assert story.classification == "BLUNDER"
    assert "allows checkmate" in composed["headline"].lower()


def test_allowing_mate_in_1_in_already_mated_position_not_forced_blunder():
    """Negative control: if position was already mated-in-3, allowing M1 uses normal EP bands."""
    fen = "4r1k1/1p2R1p1/p2p2Pp/P1pP4/5q2/1R3p2/1P1Q3P/5B1K b - - 0 34"
    pack = EvidencePack(
        fen,
        "f4d2",
        "client",
        10,
        [Line(None, 3, 10, ["f4f8", "e7e8", "f8e8"])],
        [Line(None, 1, 10, ["e7e8"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    assert story.classification != "BLUNDER"


def test_immediate_hanging_queen_outranks_best_branch_promotion_threat():
    """Suite A regression (A2_0209): a5?? hangs the b5 queen to Qxb5 (+19.18 -> -4.61).

    A hypothetical promotion on ply 7 of the best branch must not hide an immediate
    hanging queen on the played line.
    """
    fen = "k2r4/p5p1/3bP3/1Q2q2p/P3p2P/8/1PP2PP1/1K1R3R w - - 1 26"
    pack = EvidencePack(
        fen,
        "a4a5",
        "client",
        10,
        [Line(1918, None, 10, ["b5e5", "d6e5", "d1d8", "a8b7", "e6e7", "e5b2", "e7e8q", "b2c3", "e5e4", "b7c7"])],
        [Line(-461, None, 10, ["e5b5", "c2c4", "b5e8", "c4c5", "d6f4", "d1d8", "e8d8", "c5c6", "d8d3", "b1a1"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    composed = compose_from_plan(story.coaching_plan)

    assert story.classification == "BLUNDER"
    assert story.main is not None
    assert story.main.motif_id == "hanging_piece"
    assert story.main.line == "played"
    assert "queen" in composed["headline"].lower()
    assert "b5" in composed["because"].lower()
    assert "qxe5" in composed["because"].lower()


def test_double_check_outranks_discovered_check_on_same_ply():
    """Suite B regression (B5_0085): Bxf3+ delivers double check (bishop + queen).

    When both double_check and discovered_check fire on the same line and ply,
    double_check is strictly more specific and must be selected.
    """
    fen = "r3k2r/ppp2pp1/3p1nqp/4p3/2B1P1b1/3PBN2/PPP1QPK1/R5R1 b kq - 11 17"
    pack = EvidencePack(
        fen,
        "g4f3",
        "client",
        10,
        [Line(-522, None, 10, ["g4f3", "g2f3", "g6h5", "f3g2", "h5e2"])],
        [Line(-573, None, 10, ["g2f1", "f3e2", "f1e2", "g6h5", "f2f3"])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    composed = compose_from_plan(story.coaching_plan)

    assert story.main is not None
    assert story.main.motif_id == "double_check"
    assert "double check" in composed["headline"].lower()




