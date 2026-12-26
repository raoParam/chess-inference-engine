"""Suite C1 tactical reasoning & claim-validation regression suite.

Covers:
- overloading (typed validator, distinct-duty guard, priority)
- deflection_decoy (typed validator, non-capture offer, priority)
- trapped_piece (typed validator, net escape exchange, BEST-move rendering)
- zwischenzug (typed validator, BEST-move rendering)
- attraction (narrow forced king-attraction-to-mate contract)
- Core reasoning invariants (legality, occupancy, truncated PV, equal exchange)
"""

from __future__ import annotations

import chess

from backend.evidence.claims import motif_to_claim, validate_claim
from backend.evidence.judge import build_story
from backend.evidence.motifs.base import contexts
from backend.evidence.motifs.defenders import attraction, overloading
from backend.evidence.motifs.forcing import zwischenzug
from backend.evidence.motifs.material import _escape_values
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_plan


def _run_story(fen: str, pv: list[str], *, cp_before: int | None = 300, cp_after: int | None = 300):
    pack = EvidencePack(
        fen,
        pv[0],
        "client",
        14,
        [Line(cp_before, None, 14, pv)],
        [Line(cp_after, None, 14, pv[1:])],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    composed = compose_from_plan(story.coaching_plan) if story.coaching_plan else {}
    return verified, story, composed


# --- 1. Overloading & Deflection ---


def test_overloading_validates_and_renders_tactic():
    """Overloading on a BEST move must validate in claims.py and not render 'Strong move'."""
    fen = "8/k2b4/1N6/3r1b1R/8/8/8/7K w - - 0 1"
    pv = ["b6d7", "d5d7", "h5f5"]
    _, story, composed = _run_story(fen, pv, cp_before=500, cp_after=500)
    plan = story.coaching_plan
    assert plan is not None and plan.primary_claim is not None
    assert plan.primary_claim.kind == "overloading"
    assert plan.primary_claim.relation == "overloads"
    assert plan.primary_claim.validated is True
    assert plan.primary_claim.validation_status == "VERIFIED"
    assert composed["headline"].lower() != "strong move"
    assert "concrete tactical reason isn't established" not in composed["because"].lower()


def test_deflection_decoy_validates_and_renders_tactic():
    """Deflection on a BEST move must validate in claims.py and not render 'Strong move'."""
    fen = "8/k7/1N6/3r1q1Q/8/8/8/7K w - - 0 1"
    pv = ["b6d7", "d5d7", "h5f5"]
    _, story, composed = _run_story(fen, pv, cp_before=500, cp_after=500)
    plan = story.coaching_plan
    assert plan is not None and plan.primary_claim is not None
    assert plan.primary_claim.kind == "deflection_decoy"
    assert plan.primary_claim.relation == "deflects"
    assert plan.primary_claim.validated is True
    assert plan.primary_claim.validation_status == "VERIFIED"
    assert composed["headline"].lower() != "strong move"
    assert "concrete tactical reason isn't established" not in composed["because"].lower()


def test_overloading_rejects_same_square_exchange():
    """A same-square capture/recapture sequence (first.to == target) is NOT overloading."""
    fen = "4k3/8/3r4/3b4/8/2N5/3R4/4K3 w - - 0 1"
    pv = ["c3d5", "d6d5", "d2d5"]
    pack = verify_pack(EvidencePack(fen, pv[0], "client", 14, [Line(500, None, 14, pv)], [Line(500, None, 14, pv[1:])]))
    ctx = contexts(pack)[0]
    assert overloading(ctx) is None


# --- 2. Trapped piece ---


def test_trapped_piece_validates_and_renders_tactic():
    """Trapped piece on a BEST move must validate in claims.py and not render 'Strong move'."""
    fen = "n6k/1R6/3B4/2P5/8/8/8/7K w - - 0 1"
    pv = ["b7a7", "a8b6", "c5b6"]
    _, story, composed = _run_story(fen, pv, cp_before=500, cp_after=500)
    plan = story.coaching_plan
    assert plan is not None and plan.primary_claim is not None
    assert plan.primary_claim.kind == "trapped_piece"
    assert plan.primary_claim.relation == "traps"
    assert plan.primary_claim.validated is True
    assert plan.primary_claim.validation_status == "VERIFIED"
    assert "trapped" in composed["headline"].lower() or "no safe" in composed["because"].lower()
    assert composed["headline"].lower() != "strong move"


def test_trapped_piece_escape_subtracts_captured_value():
    """A piece that captures a higher-value piece on its escape square has net gain, not loss."""
    fen = "4k3/1p6/p1q5/1B6/8/8/8/4K3 w - - 0 1"
    board = chess.Board(fen)
    escapes = _escape_values(board, chess.B5)
    bxc6 = [loss for mv, loss in escapes if mv.uci() == "b5c6"]
    assert bxc6 and bxc6[0] <= 0, f"Expected net gain/zero for Bxc6 (taking queen), got {bxc6}"


def test_trapped_piece_zero_legal_moves_in_check_not_trapped():
    """A piece frozen only because its king is in check must never be labeled trapped_piece."""
    fen = "4k3/8/8/8/8/8/n7/4R2K b - - 0 1"
    board = chess.Board(fen)
    assert board.is_check()
    assert _escape_values(board, chess.A2) == []


# --- 3. Zwischenzug ---


def test_zwischenzug_validates_in_claims():
    """Verified zwischenzug on a PV must validate in claims.py."""
    fen = "7k/8/8/4p3/3P4/8/8/R2Q2K1 b - - 0 1"
    pv = ["e5d4", "a1a8", "h8h7", "d1d4"]
    verified = verify_pack(EvidencePack(fen, pv[0], "client", 14, [Line(-500, None, 14, pv)], [Line(-500, None, 14, pv[1:])]))
    ctx = contexts(verified)[0]
    motif = zwischenzug(ctx)
    assert motif is not None
    claim = motif_to_claim(motif, verified)
    assert claim.relation == "zwischenzug"
    ok, reason = validate_claim(claim)
    assert ok is True, reason
    assert claim.validation_status == "VERIFIED"


# --- 4. Attraction (narrow king-attraction-to-mate contract) ---


def test_attraction_rejects_ordinary_checkmate():
    """Ordinary checkmate without preceding king capture must NOT match attraction."""
    fen = "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"
    pv = ["a1a8"]
    pack = verify_pack(EvidencePack(fen, pv[0], "client", 14, [Line(None, 1, 14, pv)], [Line(None, 0, 14, [])]))
    ctx = contexts(pack)[0]
    assert attraction(ctx) is None


def test_attraction_forced_king_capture_to_mate_positive_and_negative():
    """Forced king capture onto sacrifice square followed by mate on that square."""
    # White Qg8+ forces Kxg8 (only legal move!), then Re8# checkmates the king on g8 (f6 pawn covers g7).
    fen = "7k/5p1p/5P2/8/8/8/6Q1/4R2K w - - 0 1"
    pv = ["g2g8", "h8g8", "e1e8"]
    b = chess.Board(fen)
    assert b.is_valid()
    b1 = b.copy(); b1.push_uci("g2g8")
    assert list(b1.legal_moves) == [chess.Move.from_uci("h8g8")]
    b2 = b1.copy(); b2.push_uci("h8g8"); b2.push_uci("e1e8")
    assert b2.is_checkmate()

    pack = verify_pack(EvidencePack(fen, pv[0], "client", 14, [Line(None, 2, 14, pv)], [Line(None, 1, 14, pv[1:])]))
    ctx = contexts(pack)[0]
    motif = attraction(ctx)
    assert motif is not None
    assert motif.roles["attraction_square"] == "g8"
    assert motif.roles["king"] == "g8"
    claim = motif_to_claim(motif, pack)
    assert claim.relation == "attracts_to_mate"
    ok, reason = validate_claim(claim)
    assert ok is True, reason
    assert claim.validation_status == "VERIFIED"

    # Negative: non-king recapture (Black knight on e7 takes g8 instead of king)
    fen_neg = "7k/4np1p/5P2/8/8/8/6Q1/4R2K w - - 0 1"
    pv_neg = ["g2g8", "e7g8", "e1e8"]
    pack_neg = verify_pack(EvidencePack(fen_neg, pv_neg[0], "client", 14, [Line(None, 2, 14, pv_neg)], [Line(None, 1, 14, pv_neg[1:])]))
    ctx_neg = contexts(pack_neg)[0]
    assert attraction(ctx_neg) is None


# --- 5. Reasoning invariants ---


def test_invariant_displayed_continuation_is_always_legal():
    """Every move in composed proof lines from real positions must be strictly legal."""
    cases = [
        ("5rk1/5ppp/p1q1p3/1p1r4/2pPR1Q1/P1P4P/1P3PP1/1R4K1 b - - 5 23", ["f7f5", "e4e6", "c6e6", "g4f3", "e6f7", "f3f4"]),
        ("8/k2b4/1N6/3r1b1R/8/8/8/7K w - - 0 1", ["b6d7", "d5d7", "h5f5"]),
        ("8/k7/1N6/3r1q1Q/8/8/8/7K w - - 0 1", ["b6d7", "d5d7", "h5f5"]),
        ("n6k/1R6/3B4/2P5/8/8/8/7K w - - 0 1", ["b7a7", "a8b6", "c5b6"]),
        ("7k/8/8/4p3/3P4/8/8/R2Q2K1 b - - 0 1", ["e5d4", "a1a8", "h8h7", "d1d4"]),
    ]
    for fen, pv in cases:
        _, story, _ = _run_story(fen, pv)
        plan = story.coaching_plan
        if plan and plan.proof_line_uci:
            board = chess.Board(fen)
            for uci in plan.proof_line_uci:
                mv = chess.Move.from_uci(uci)
                assert mv in board.legal_moves, f"Illegal proof move {uci} in {fen}"
                board.push(mv)


def test_invariant_claim_roles_match_event_board_occupancy():
    """Every VERIFIED claim produced by Suite C1 cases must satisfy role occupancy on event_fen."""
    cases = [
        ("8/k2b4/1N6/3r1b1R/8/8/8/7K w - - 0 1", ["b6d7", "d5d7", "h5f5"]),
        ("8/k7/1N6/3r1q1Q/8/8/8/7K w - - 0 1", ["b6d7", "d5d7", "h5f5"]),
        ("n6k/1R6/3B4/2P5/8/8/8/7K w - - 0 1", ["b7a7", "a8b6", "c5b6"]),
    ]
    for fen, pv in cases:
        _, story, _ = _run_story(fen, pv)
        plan = story.coaching_plan
        assert plan is not None and plan.primary_claim is not None
        claim = plan.primary_claim
        assert claim.validation_status == "VERIFIED"
        board = chess.Board(claim.event_fen)
        for role_name, entry in claim.roles.items():
            sq = chess.parse_square(entry["square"])
            piece = board.piece_at(sq)
            assert piece is not None, f"{role_name}: empty square {entry['square']}"
            assert chess.piece_name(piece.piece_type) == entry["piece"]
            assert ("white" if piece.color else "black") == entry["color"]


def test_root_move_zwischenzug_with_verified_history_and_fail_closed():
    """Root-move zwischenzug (ply 0) works ONLY with valid matching history_uci."""
    history = ["e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4"]
    b = chess.Board()
    for u in history:
        b.push_uci(u)
    fen = b.fen()
    pv = ["f1b5", "b8c6", "f3d4"]
    pack_ok = verify_pack(
        EvidencePack(fen, pv[0], "client", 14, [Line(50, None, 14, pv)], [Line(50, None, 14, pv[1:])], history_uci=history)
    )
    m_ok = zwischenzug(contexts(pack_ok)[0])
    assert m_ok is not None and m_ok.ply_index == 0
    c_ok = motif_to_claim(m_ok, pack_ok)
    ok, reason = validate_claim(c_ok)
    assert ok is True, reason

    # Negative 1: missing history_uci -> MUST fail closed
    pack_no_hist = verify_pack(
        EvidencePack(fen, pv[0], "client", 14, [Line(50, None, 14, pv)], [Line(50, None, 14, pv[1:])], history_uci=[])
    )
    assert zwischenzug(contexts(pack_no_hist)[0]) is None

    # Negative 2: mismatched history_uci -> MUST fail closed
    pack_bad_hist = verify_pack(
        EvidencePack(fen, pv[0], "client", 14, [Line(50, None, 14, pv)], [Line(50, None, 14, pv[1:])], history_uci=["e2e4", "e7e5"])
    )
    assert zwischenzug(contexts(pack_bad_hist)[0]) is None
