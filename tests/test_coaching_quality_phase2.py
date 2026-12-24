"""Regression tests for Phase 2 bounded coaching quality corrections.

Covers:
1. Causal relevance gating (BOOK/STATIC/GOOD opening moves must not adopt incidental delayed pins).
2. Exact branch/ply/UCI/EPD proof-line consistency (never SAN matching alone).
3. Material accounting fixes in `hanging_piece` (equal trades and favorable recaptures).
4. Headline/body/lesson alignment, label hygiene, capitalization, and honest fallback.
5. Positive retention of genuinely relevant delayed tactics, promotion blockades, forks, and mates.
"""

from __future__ import annotations

import chess

from backend.evidence.causal import claim_matches_proof_line
from backend.evidence.judge import build_story
from backend.evidence.motifs.base import LineContext
from backend.evidence.motifs.exchanges import hanging_piece
from backend.evidence.timeline import replay
from backend.evidence.types import ChessClaim, CoachingPlan, EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_plan, compose_from_story


def _san_to_uci(fen: str, sans: list[str]) -> list[str]:
    board = chess.Board(fen)
    ucis: list[str] = []
    for san in sans:
        mv = board.parse_san(san)
        ucis.append(mv.uci())
        board.push(mv)
    return ucis


def _make_pack(
    fen: str,
    played_sans: list[str],
    best_sans: list[str],
    played_cp: int,
    best_cp: int,
    *,
    depth: int = 16,
    played_mate: int | None = None,
    best_mate: int | None = None,
) -> EvidencePack:
    played_uci = _san_to_uci(fen, played_sans)
    best_uci = _san_to_uci(fen, best_sans)
    return EvidencePack(
        fen_before=fen,
        move_uci=played_uci[0],
        engine="phase2-fixture",
        depth_reached=depth,
        before_lines=[
            Line(best_cp, best_mate, depth, best_uci),
            Line(played_cp, played_mate, depth, played_uci),
        ],
        after_lines=[Line(played_cp, played_mate, depth, played_uci[1:])],
    )


# ---------------------------------------------------------------------------
# 1. Causal relevance: documented Phase 2 failures
# ---------------------------------------------------------------------------

def test_param_g1_ply1_d4_does_not_surface_delayed_g2_h1_pin():
    fen = chess.STARTING_FEN
    pack = _make_pack(
        fen,
        ["d4", "Nf6", "c4", "b6", "Nc3", "Bb7", "d5"],
        ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6"],
        played_cp=23,
        best_cp=39,
    )
    story = build_story(verify_pack(pack), opening_book_hit=True)
    rendered = compose_from_story(story)
    assert "pawn on g2 cannot move safely" not in rendered["because"]
    assert "rook on h1" not in rendered["because"]
    assert ", The " not in rendered["because"]


def test_param_g2_ply7_castle_does_not_leak_undisplayed_f6_pin():
    fen = "r1bqkbnr/pp2pppp/2n5/2pp4/8/5NP1/PPPPPPBP/RNBQK2R w KQkq - 2 4"
    pack = _make_pack(
        fen,
        ["O-O", "e5", "d3", "Nf6", "c4", "d4"],
        ["d4", "Nf6", "Bg5", "e6", "O-O"],
        played_cp=-13,
        best_cp=35,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "knight on f6 cannot move safely" not in rendered["because"]
    assert "queen on d8" not in rendered["because"]
    assert ", The " not in rendered["because"]


def test_param_g1_ply43_rfe1_never_claims_bxb4_outside_proof_line():
    fen = "r4rk1/pp3pbp/6p1/2pP4/8/BPP2B2/3n1PPP/R4RK1 w - - 1 22"
    pack = _make_pack(
        fen,
        ["Rfe1", "Nxf3+", "gxf3", "Bxc3", "Bxc5", "Rfd8", "Be7"],
        ["Rfd1", "Nxf3+", "gxf3", "Bxc3", "Rac1", "Bd4"],
        played_cp=-417,
        best_cp=-46,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "Bxb4" not in rendered["because"]
    assert "loses the bishop for a bishop" not in rendered["because"]


def test_param_g2_ply21_e3_mistake_has_honest_specific_fallback():
    fen = "r2qr1k1/pp3ppp/2nb1n2/2p1pb2/2Pp4/1P1P1NP1/PB1NPPBP/R2QR1K1 w - - 0 11"
    pack = _make_pack(
        fen,
        ["e3", "Qd7", "exd4", "cxd4", "Qc2"],
        ["Ng5", "Be7", "Nge4", "Nxe4", "Nxe4", "Qd7", "e3", "Rad8", "exd4", "cxd4", "Bc1", "Bg4"],
        played_cp=-289,
        best_cp=-79,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "The reason may be a few moves deep." not in rendered["because"]
    assert "Ng5" in rendered["because"]


def test_crazzy_g2_ply48_d4_never_blames_move_with_beneficial_capture():
    fen = "2r2rk1/1b5p/p5pP/1p1pP1q1/5p2/2N2P1R/PP2Q1P1/1K2R3 b - - 0 24"
    pack = _make_pack(
        fen,
        ["d4", "Ne4", "Qxe5", "Qd3", "Bd5", "Rhh1", "Bc4"],
        ["b4", "Nd1", "Rc3"],
        played_cp=-76,
        best_cp=-207,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "queen on g5 can take the pawn on e5 for free" not in rendered["because"].lower()


# ---------------------------------------------------------------------------
# 2. Exact proof-line consistency (branch, ply, UCI, EPD)
# ---------------------------------------------------------------------------

def test_claim_matches_proof_line_checks_branch_ply_uci_and_epd():
    fen = chess.STARTING_FEN
    pv_played = _san_to_uci(fen, ["d4", "Nf6", "c4", "b6", "Nc3", "Bb7", "d5"])
    board = chess.Board(fen)
    for uci in pv_played[:6]:
        board.push_uci(uci)
    event_fen = board.fen()

    claim = ChessClaim(
        "pin:played:5:0", "pin", "pins",
        {
            "pinner": {"color": "black", "piece": "bishop", "square": "b7"},
            "pinned": {"color": "white", "piece": "pawn", "square": "g2"},
            "behind": {"color": "white", "piece": "rook", "square": "h1"},
        },
        event_fen, fen, 6, 5, "played", "delayed", "OBSERVED",
        move_san="Bb7", move_uci=pv_played[5],
        validated=True, validation_status="VERIFIED",
        causal_proof_status="SUPPORTED",
    )

    assert claim_matches_proof_line(claim, fen, pv_played, "played") is True
    # Wrong branch must reject.
    assert claim_matches_proof_line(claim, fen, pv_played, "best") is False
    # Truncated proof line missing event ply must reject.
    assert claim_matches_proof_line(claim, fen, pv_played[:4], "played") is False
    # Wrong UCI at same ply must reject even if claim had a SAN string.
    tampered = pv_played.copy()
    tampered[5] = chess.Move.from_uci("c8a6").uci()
    assert claim_matches_proof_line(claim, fen, tampered, "played") is False


def test_compose_downgrades_mismatched_proof_line_and_labels_best_line():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    pv_best = _san_to_uci(fen, ["e4", "e5"])
    board = chess.Board(fen)
    board.push_uci(pv_best[0])
    event_fen = board.fen()

    best_claim = ChessClaim(
        "fork:best:0:0", "fork", "forks",
        {"forker": {"color": "white", "piece": "pawn", "square": "e4"}},
        event_fen, fen, 1, 0, "best", "immediate", "PREVENTED",
        move_san="e4", move_uci=pv_best[0],
        validated=True, validation_status="VERIFIED",
        assertion_kind="COUNTERFACTUAL", causal_proof_status="SUPPORTED",
        fact="The pawn on e4 attacks central squares.",
    )
    plan_ok = CoachingPlan(
        plan_id="p:best",
        primary_claim=best_claim,
        supporting_claims=[],
        causal_comparison=None,
        preferred_san="e4",
        proof_line_san=["e4", "e5"],
        evidence_status="FULL",
        limitations=[],
        classification="INACCURACY",
        mover="white",
        played_san="d4",
        render_strategy="COUNTERFACTUAL_DIFFERENCE",
        proof_line_source="best",
        proof_line_uci=pv_best,
    )
    out = compose_from_plan(plan_ok)
    assert out["because"].startswith("In the better line starting with e4, the pawn on e4")

    # Same claim paired with WRONG proof line source must downgrade.
    plan_bad = CoachingPlan(
        **{**plan_ok.__dict__, "proof_line_source": "played", "proof_line_uci": _san_to_uci(fen, ["d4"])}
    )
    out_bad = compose_from_plan(plan_bad)
    assert "the pawn on e4 attacks central squares" not in out_bad["because"]


# ---------------------------------------------------------------------------
# 3. Material accounting in hanging_piece (Nxd6, Bxf4, Nxd5, dxe5)
# ---------------------------------------------------------------------------

def _run_hanging_on_line(fen: str, sans: list[str], played_cp: int, best_cp: int):
    pack = _make_pack(fen, sans, sans, played_cp=played_cp, best_cp=best_cp)
    verified = verify_pack(pack)
    tl = replay(fen, verified.played_line)
    boards = [chess.Board(fen)] + [chess.Board(ply.fen_after) for ply in tl.plies]
    ctx = LineContext(verified, "played", tl, boards, [], tl, tl)
    return hanging_piece(ctx)


def test_equal_knight_for_bishop_trade_nxd6_not_reported_as_hanging():
    fen = "3r3r/pp2k1Np/3b1nb1/2p5/2N1p1P1/2P1B2P/PP3P2/R2K3R w - - 1 17"
    finding = _run_hanging_on_line(
        fen,
        ["Nxd6", "Rxd6+", "Ke2", "Kf7", "Nf5", "Bxf5", "gxf5"],
        played_cp=74,
        best_cp=190,
    )
    assert finding is None or "loses the knight for a bishop" not in finding.fact


def test_equal_bishop_recapture_bxf4_not_reported_as_hanging_bishop():
    fen = "r1b2rk1/1pq2ppp/p1nb1n2/2pp4/5P2/NPPP1N2/P3B1PP/R1BQ1RK1 w - - 1 13"
    finding = _run_hanging_on_line(
        fen,
        ["Ng5", "h6", "Nf3", "Bxf4", "Bxf4", "Qxf4", "Qd2", "Qxd2", "Nxd2"],
        played_cp=-324,
        best_cp=-166,
    )
    assert finding is None or "loses the bishop for a bishop" not in finding.fact


def test_pawn_recaptures_knight_dxe5_not_reported_as_losing_pawn_for_knight():
    fen = "r4rk1/pb5p/1pn3pP/3pN1q1/3P1p2/2NB1PnR/PP1Q2P1/2KR4 w - - 2 19"
    finding = _run_hanging_on_line(
        fen,
        ["Kb1", "Nxe5", "dxe5", "Qxe5", "Rh4", "Rae8"],
        played_cp=-52,
        best_cp=70,
    )
    assert finding is None or "loses the pawn for a knight" not in finding.fact


def test_equal_knight_for_knight_trade_nxd5_not_reported_as_hanging():
    fen = "r1bqkbnr/pp3ppp/2n1p3/2pp4/4PP2/2N2N2/PPPP2PP/R1BQKB1R w KQkq - 0 5"
    finding = _run_hanging_on_line(
        fen,
        ["Bb5", "Nf6", "exd5", "Nxd5", "Nxd5", "exd5"],
        played_cp=-3,
        best_cp=-3,
    )
    assert finding is None or "loses the knight for a knight" not in finding.fact


# ---------------------------------------------------------------------------
# 4. Headline/body hygiene (no 'generic mate', no uncertainty headline on BEST/GREAT)
# ---------------------------------------------------------------------------

def test_positive_insufficient_evidence_uses_strong_move_headline():
    plan = CoachingPlan(
        plan_id="p:pos",
        primary_claim=None,
        supporting_claims=[],
        causal_comparison=None,
        preferred_san="Bg6",
        proof_line_san=["Bg6"],
        evidence_status="FULL",
        limitations=[],
        classification="GREAT",
        mover="black",
        played_san="Bg6",
        render_strategy="EVIDENCE_INSUFFICIENT",
    )
    out = compose_from_plan(plan)
    assert out["headline"] == "Strong move"
    assert "needs a closer look" not in out["headline"].lower()


def test_generic_mate_internal_label_is_sanitized():
    fen = "5krr/pp3p2/2nb3p/2p1p3/2PpPqQP/BP1P3K/P2N1P2/R3R1N1 b - - 0 28"
    claim = ChessClaim(
        "mate:played:2:0", "generic_mate", "mates",
        {
            "king": {"color": "white", "piece": "king", "square": "h2"},
            "checker": {"color": "black", "piece": "queen", "square": "g2"},
        },
        fen, fen, 2, 2, "played", "immediate", "SUPPORTED_CAUSAL",
        validated=True, validation_status="VERIFIED",
        assertion_kind="CAUSAL_EXPLANATION", causal_proof_status="PROVEN",
        fact="Qg2# is generic mate.",
    )
    plan = CoachingPlan(
        plan_id="p:mate",
        primary_claim=claim,
        supporting_claims=[],
        causal_comparison=None,
        preferred_san="Qxg4+",
        proof_line_san=["Qxg4+", "Kh2", "Qg2#"],
        evidence_status="FULL",
        limitations=[],
        classification="BEST",
        mover="black",
        played_san="Qxg4+",
        tactic_headline="Generic mate",
        render_strategy="DIRECT_TACTIC",
    )
    out = compose_from_plan(plan)
    assert "generic mate" not in out["because"].lower()
    assert "mate" in out["because"].lower()


# ---------------------------------------------------------------------------
# 5. Positive retention: genuine delayed tactic, blockade, fork, mate
# ---------------------------------------------------------------------------

def test_crazzy_g1_ply53_nxd4_retains_discovered_check():
    fen = "r6r/1pq2p1k/p2b1p1B/7Q/3p4/1Pp5/P1N3P1/1R5K w - - 3 27"
    pack = _make_pack(
        fen,
        ["Nxd4", "Bf8", "Bf4+", "Kg8", "Qxh8+", "Kxh8", "Bxc7", "Rc8", "Bb6", "Kh7", "Ba5"],
        ["Nxd4", "Bf8", "Bf4+", "Kg8", "Qxh8+", "Kxh8", "Bxc7", "Rc8", "Bb6", "Kh7", "Ba5"],
        played_cp=360,
        best_cp=346,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "uncovers check" in rendered["because"].lower()
    assert "bf4+" in rendered["because"].lower()
    assert "needs a closer look" not in rendered["headline"].lower()


def test_param_g1_ply66_kg7_retains_promotion_blockade():
    fen = "r5k1/3P1p1p/5bp1/2R5/p7/5P2/5P1P/2B3K1 b - - 2 33"
    pack = _make_pack(
        fen,
        ["Kg7", "Rc8", "Ra7", "d8=R", "Bxd8", "Rxd8", "a3", "Rd2", "a2", "Bb2+", "Kh6", "Ba1"],
        ["Rd8", "Rc7", "a3", "Bxa3"],
        played_cp=163,
        best_cp=0,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "blockade" in rendered["headline"].lower()
    assert "d8" in rendered["because"]


def test_param_g2_ply43_ba3_retains_g4_fork():
    fen = "1r5r/pp1q1pk1/2nb3p/2p1p1pn/2PpP1bP/1P1P1NPB/PB1N1P1K/R3RQ2 w - - 8 22"
    pack = _make_pack(
        fen,
        ["Ba3", "Bxh3", "Qxh3", "g4", "Qg2", "gxf3", "Qxf3", "Nf6", "Kg2", "Rbg8"],
        ["Bxg4", "Qxg4", "Qh3", "Qxh3+", "Kxh3", "Be7"],
        played_cp=-550,
        best_cp=-109,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "fork" in rendered["because"].lower()
    assert "g4" in rendered["because"]


def test_crazzy_g2_ply62_rd1_mate_retained():
    fen = "3r2k1/Q6p/p5pP/1p2Pq2/4Rp2/7R/PP4P1/K7 b - - 0 31"
    pack = _make_pack(
        fen,
        ["Rd1#"],
        ["Rd1#"],
        played_cp=-999,
        best_cp=-999,
        played_mate=-1,
        best_mate=-1,
    )
    story = build_story(verify_pack(pack))
    rendered = compose_from_story(story)
    assert "checkmate" in rendered["headline"].lower()
    assert "rd1#" in rendered["because"].lower()
