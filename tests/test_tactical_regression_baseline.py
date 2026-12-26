"""Permanent deterministic tactical regression baseline from Suites A & B.

Fast, zero-Stockfish, zero-LLM suite verifying Chesslysis's core tactical
detectors, priority rules, negative controls, and evidence handling against
independently verified positions from the 8,000-position Suite A + B offline
stress-test datasets.

Run directly:
    python -m pytest tests/test_tactical_regression_baseline.py -v
"""

from __future__ import annotations

import pytest

from backend.evidence.judge import build_story
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_plan


def _analyze(fen: str, move_uci: str, before: Line, after: Line):
    pack = EvidencePack(fen, move_uci, "client", before.depth, [before], [after])
    verified = verify_pack(pack)
    story = build_story(verified)
    composed = compose_from_plan(story.coaching_plan) if story.coaching_plan else {}
    return verified, story, composed


# --- Suite A anchors: hanging piece, ignored threat, mate-in-1, back-rank mate, controls ---


def test_baseline_a1_hanging_queen_ignored_threat():
    """Suite A anchor: 1.e4 e5 2.Qh5 Nf6 3.Nc3?? leaves the queen hanging to Nxh5."""
    _, story, composed = _analyze(
        "rnbqkbnr/pppp1ppp/8/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 0 3".replace(
            "rnbqkbnr", "rnbqkb1r"
        ).replace("/8/", "/5n2/", 1),
        "b1c3",
        Line(20, None, 14, ["h5e5", "f8e7", "e5g5", "e8g8"]),
        Line(-900, None, 14, ["f6h5", "g1f3", "b8c6", "f1c4"]),
    )
    assert story.classification == "BLUNDER"
    assert story.main is not None and story.main.motif_id == "hanging_piece"
    assert "queen" in composed["headline"].lower()


def test_baseline_a3_allow_mate_in_one_from_losing_position_is_blunder():
    """Suite A (A1_0067): turning a non-mated losing position into M1 is BLUNDER."""
    _, story, composed = _analyze(
        "4r1k1/1p2R1p1/p2p2Pp/P1pP4/5q2/1R3p2/1P1Q3P/5B1K b - - 0 34",
        "f4d2",
        Line(633, None, 10, ["f4f8", "e7e8", "f8e8"]),
        Line(None, 1, 10, ["e7e8"]),
    )
    assert story.classification == "BLUNDER"
    assert "allows checkmate" in composed["headline"].lower()


def test_baseline_a4_back_rank_mate_threat_explained():
    """Suite A (A4_0078): Qxg4?? allows Qxd1# back-rank mate."""
    _, story, composed = _analyze(
        "5k2/5p1p/6p1/1p2q3/2p1p1n1/1P2P3/P1R1QPPP/6K1 w - - 0 26",
        "e2g4",
        Line(255, None, 10, ["g2g3", "e5h5", "h2h4"]),
        Line(None, -3, 10, ["e5a1", "c2c1", "a1c1", "g4d1", "c1d1"]),
    )
    assert story.classification == "BLUNDER"
    assert "allows checkmate" in composed["headline"].lower()
    assert "back-rank mate" in composed["because"].lower()


def test_baseline_a5_equal_exchange_negative_control():
    """Suite A negative control: equal bishop trade is NOT a hanging piece."""
    _, story, _ = _analyze(
        "4k3/2p5/3b4/8/1B6/8/8/4K3 w - - 0 1",
        "b4d6",
        Line(0, None, 14, ["b4d6", "c7d6"]),
        Line(0, None, 14, ["c7d6"]),
    )
    assert story.classification not in ("BLUNDER", "MISTAKE")
    assert story.main is None or getattr(story.main, "motif_id", None) != "hanging_piece"


def test_baseline_a6_sound_sacrifice_negative_control():
    """Suite A (A6_0167): Bg3+! is a compensated sacrifice, not a blunder."""
    _, story, _ = _analyze(
        "1r2q1k1/2R4p/3pNp2/3P4/1p3pbb/1BP5/1P3PPK/Q4R2 b - - 0 28",
        "h4g3",
        Line(-753, None, 10, ["h4g3", "h2g1", "e8h5"]),
        Line(-753, None, 10, ["h2g1", "e8h5"]),
    )
    assert story.classification not in ("BLUNDER", "MISTAKE", "INACCURACY")


def test_baseline_a2_hanging_queen_outranks_best_line_promotion():
    """Suite A (A2_0209): a5?? hanging the b5 queen outranks best-branch promotion."""
    _, story, composed = _analyze(
        "k2r4/p5p1/3bP3/1Q2q2p/P3p2P/8/1PP2PP1/1K1R3R w - - 1 26",
        "a4a5",
        Line(1918, None, 10, ["b5e5", "d6e5", "d1d8", "a8b7", "e6e7", "e5b2", "e7e8q", "b2c3", "e5e4", "b7c7"]),
        Line(-461, None, 10, ["e5b5", "c2c4", "b5e8", "c4c5", "d6f4", "d1d8", "e8d8", "c5c6", "d8d3", "b1a1"]),
    )
    assert story.classification == "BLUNDER"
    assert story.main is not None and story.main.motif_id == "hanging_piece"
    assert "queen" in composed["headline"].lower()
    assert "b5" in composed["because"].lower()


# --- Suite B anchors: fork, pin, skewer, discovered attack/check, double check ---


@pytest.mark.parametrize(
    ("case_id", "fen", "move_uci", "before", "after", "expected_motif", "expected_headline_terms", "expected_because_terms", "forbid_unproven_win"),
    [
        (
            "B1_0120_fork",
            "5rk1/5ppp/p1q1p3/1p1r4/2pPR1Q1/P1P4P/1P3PP1/1R4K1 b - - 5 23",
            "f7f5",
            Line(-411, None, 10, ["f7f5", "e4e6", "c6e6", "g4f3", "e6f7", "f3f4"]),
            Line(-486, None, 10, ["g4f4", "f5e4", "f4e4", "c6e8", "b1e1", "d5d8"]),
            "fork",
            ("fork",),
            ("pawn", "f5", "rook", "e4", "queen", "g4"),
            False,
        ),
        (
            "B2_0107_pin",
            "8/5R2/p1r2bp1/5k1p/3B1P1P/6P1/3K4/8 b - - 3 49",
            "c6d6",
            Line(-277, None, 10, ["c6d6", "d2e3", "d6d4", "f7f6", "f5f6", "e3d4"]),
            Line(-479, None, 10, ["d2e2", "d6d4", "f7c7", "d4d6", "c7c4", "f5g4"]),
            "pin",
            ("pin",),
            ("bishop", "d4", "king", "d2"),
            False,
        ),
        (
            "B3_0086_skewer",
            "r4k2/p6R/1p6/2p5/8/5N1P/Pr3PP1/6K1 w - - 0 26",
            "h7h8",
            Line(444, None, 10, ["h7h8", "f8e7", "h8a8", "b2a2", "f3e5", "a2a4"]),
            Line(396, None, 10, ["f8e7", "h8a8", "b2a2", "g2g4", "b6b5", "a8b8"]),
            "skewer",
            ("skewer",),
            ("king", "f8", "rook", "a8"),
            False,
        ),
        (
            "B4_0091_discovered_check",
            "4rr2/pp1b3p/5npk/q1p3N1/8/2N1Q3/PP3PPP/R3K2R w KQ - 8 20",
            "g5e6",
            Line(None, 2, 10, ["g5e6", "h6h5", "e3h3"]),
            Line(None, 1, 10, ["h6h5", "e3h3"]),
            "discovered_check",
            ("line leads to checkmate",),
            ("ne6+", "e3", "qh3#", "leads to mate"),
            True,
        ),
        (
            "B5_0085_double_check",
            "r3k2r/ppp2pp1/3p1nqp/4p3/2B1P1b1/3PBN2/PPP1QPK1/R5R1 b kq - 11 17",
            "g4f3",
            Line(-522, None, 10, ["g4f3", "g2f3", "g6h5", "f3g2", "h5e2"]),
            Line(-573, None, 10, ["g2f1", "f3e2", "f1e2", "g6h5", "f2f3"]),
            "double_check",
            ("double check",),
            ("bxf3+", "two pieces"),
            True,
        ),
    ],
)
def test_baseline_suite_b_motifs(
    case_id,
    fen,
    move_uci,
    before,
    after,
    expected_motif,
    expected_headline_terms,
    expected_because_terms,
    forbid_unproven_win,
):
    """Suite B verified positive anchors across fork, pin, skewer, discovered, and double check."""
    _, story, composed = _analyze(fen, move_uci, before, after)
    assert story.main is not None, f"{case_id}: expected main motif {expected_motif}"
    assert story.main.motif_id == expected_motif, f"{case_id}: got {story.main.motif_id}"

    headline = (composed.get("headline") or "").lower()
    because = (composed.get("because") or "").lower()
    assert any(term in headline for term in expected_headline_terms), (
        f"{case_id}: headline {headline!r} missing any of {expected_headline_terms}"
    )
    for term in expected_because_terms:
        assert term in because, f"{case_id}: because {because!r} missing {term!r}"
    if forbid_unproven_win:
        assert "wins " not in because and "for free" not in because, (
            f"{case_id}: explanation claimed unproven material win: {because!r}"
        )


def test_baseline_truncated_pv_warning_and_no_fabricated_mate():
    """Truncated/contradictory mate score must emit mate_unverified and not fabricate BLUNDER."""
    verified, story, _ = _analyze(
        "4r1k1/1p2R1p1/p2p2Pp/P1pP4/5q2/1R3p2/1P1Q3P/5B1K b - - 0 34",
        "f4d2",
        Line(633, None, 10, ["f4f8", "e7e8", "f8e8"]),
        Line(600, 1, 10, ["b3b7"]),
    )
    assert "mate_unverified:after_lines[0]" in verified.warnings
    assert story.classification != "BLUNDER"


def test_mate_rendering_immediate_checkmate():
    """Immediate checkmate on ply 0 uses 'delivers checkmate' wording."""
    _, story, composed = _analyze(
        "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",
        "a1a8",
        Line(None, 1, 10, ["a1a8"]),
        Line(None, 0, 10, []),
    )
    assert story.main is not None
    assert "delivers checkmate" in composed["headline"].lower()
    assert "ra8#" in composed["because"].lower()


def test_mate_rendering_later_mate_on_played_pv_is_distinct_and_unproven():
    """Later mate on played PV (B4_0091) never claims Ne6+ itself is checkmate or PROVEN."""
    _, story, composed = _analyze(
        "4rr2/pp1b3p/5npk/q1p3N1/8/2N1Q3/PP3PPP/R3K2R w KQ - 8 20",
        "g5e6",
        Line(None, 2, 10, ["g5e6", "h6h5", "e3h3"]),
        Line(None, 1, 10, ["h6h5", "e3h3"]),
    )
    plan = story.coaching_plan
    assert plan is not None and plan.primary_claim is not None
    assert plan.primary_claim.causal_proof_status == "UNPROVEN"
    assert plan.render_strategy == "DIRECT_TACTIC"
    headline = composed["headline"].lower()
    because = composed["because"].lower()
    assert headline == "line leads to checkmate"
    assert "delivers checkmate" not in headline
    assert "uncovers check" in because
    assert "e3" in because
    assert "qh3#" in because
    assert "every reply" not in because
    assert "by force" not in because
    assert composed["line"] == "Ne6+ Kh5 Qh3#"


def test_mate_rendering_only_on_best_branch_does_not_leak_played_delivery():
    """Missing mate-in-1 (mate exists only on best branch) must never claim 'delivers checkmate'."""
    _, story, composed = _analyze(
        "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",
        "g1f1",
        Line(None, 1, 10, ["a1a8"]),
        Line(500, None, 10, ["g8f8", "f1e2"]),
    )
    headline = (composed.get("headline") or "").lower()
    assert "delivers checkmate" not in headline
    assert "line leads to checkmate" not in headline
    assert story.classification in ("BLUNDER", "MISTAKE", "INACCURACY")


def test_mate_rendering_invalid_mate_pv_no_invented_mate():
    """Invalid mate score on a non-mating PV must never invent a mate headline."""
    verified, _, composed = _analyze(
        "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",
        "g1f1",
        Line(0, 1, 10, ["h2h3"]),
        Line(0, None, 10, ["g8f8"]),
    )
    assert "mate_unverified:before_lines[0]" in verified.warnings
    assert "checkmate" not in (composed.get("headline") or "").lower()
    assert "leads to mate" not in (composed.get("because") or "").lower()
