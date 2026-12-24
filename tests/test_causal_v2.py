"""Comprehensive positive and negative tests for Chesslysis V2 review fixes.

Covers:
- P0-1: Claim-first CoachingPlan selection & INCIDENTAL shared-branch tactics
- P0-2: Independent validate_claim() relation/role/geometry verification
- P0-3: Paired-branch counterfactual comparison & Rd8 promotion blockade
- P0-4: Explicit NormalizedScore (CP/MATE/TERMINAL/UNKNOWN) & NOT_EVALUATED
- P1-1: Preexisting promotion threat vs genuine supports_promotion
- P1-3: Plan-driven compose_from_plan() & coaching_plan in build_story_prompt()
"""

from __future__ import annotations

import chess

from backend.evidence.causal import build_coaching_plan, compare_branches
from backend.evidence.claims import validate_claim
from backend.evidence.judge import build_story
from backend.evidence.types import (
    CausalComparison,
    ChessClaim,
    CoachingPlan,
    EvidencePack,
    Line,
    VerifiedPack,
)
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_plan
from backend.explanation.story_prompt import build_story_prompt
from backend.inference.classifier import verified_classification
from backend.services.scoring import normalize_score_fields, normalized_score_to_eval


def test_missing_scores_return_unknown_and_not_evaluated():
    """Missing non-terminal scores must NEVER silently become 0.0."""
    board = chess.Board()
    norm = normalize_score_fields(None, None, board, depth=12)
    assert norm.kind == "UNKNOWN"
    assert norm.proof_status == "MISSING"
    assert normalized_score_to_eval(norm) is None

    # Stalemate IS an independently verified terminal draw (0.0).
    stalemate = chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    assert stalemate.is_stalemate()
    st_norm = normalize_score_fields(None, None, stalemate)
    assert st_norm.kind == "TERMINAL"
    assert st_norm.terminal == "draw"
    assert normalized_score_to_eval(st_norm) == 0.0

    # verified_classification must return NOT_EVALUATED for missing before or after.
    pack_missing_after = EvidencePack(
        fen_before="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        move_uci="e2e4",
        engine="fixture",
        depth_reached=12,
        before_lines=[Line(20, None, 12, ["e2e4"])],
        after_lines=[Line(None, None, 12, [])],
    )
    grade, _, loss = verified_classification(verify_pack(pack_missing_after))
    assert grade == "NOT_EVALUATED"
    assert loss == 0.0


def test_per_line_mate_verified_distinguishes_truncated_from_proven():
    """A truncated legal mate PV must have mate_verified=False and pv_complete=False."""
    fen_before = "5k2/5p1p/5K2/8/8/8/8/4Q3 w - - 0 1"
    truncated_pack = EvidencePack(
        fen_before=fen_before,
        move_uci="e1e7",
        engine="fixture",
        depth_reached=16,
        before_lines=[Line(None, 2, 16, ["e1e7", "f8g8"])],
        after_lines=[Line(None, 1, 16, ["f8g8"])],
    )
    verified = verify_pack(truncated_pack)
    assert verified.pack.after_lines[0].mate_verified is False
    assert verified.pack.after_lines[0].pv_complete is False
    assert verified.mate_verified is False
    assert "mate_truncated:after_lines[0]" in verified.warnings


def test_validate_claim_rejects_invalid_pin_and_fork_roles():
    """Independent validator must reject color/role/geometry errors on event_fen."""
    # Real pin: Black bishop e5 pins White pawn c3 against White rook a1.
    pin_fen = "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1"
    good_pin = ChessClaim(
        claim_id="pin:1",
        kind="pin",
        relation="pins",
        roles={
            "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
            "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
            "behind": {"color": "white", "piece": "rook", "square": "a1"},
        },
        event_fen=pin_fen,
        root_fen=pin_fen,
        position_index=0,
        ply_index=0,
        line="played",
        temporal_scope="immediate",
        causal_role="OBSERVED",
    )
    ok, _ = validate_claim(good_pin)
    assert ok and good_pin.validated and good_pin.validation_status == "VERIFIED"

    # Reversed pin claiming rook on a1 pins pawn on c3 against bishop on e5 MUST FAIL!
    bad_pin = ChessClaim(
        claim_id="pin:bad",
        kind="pin",
        relation="pins",
        roles={
            "pinner": {"color": "white", "piece": "rook", "square": "a1"},
            "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
            "behind": {"color": "black", "piece": "bishop", "square": "e5"},
        },
        event_fen=pin_fen,
        root_fen=pin_fen,
        position_index=0,
        ply_index=0,
        line="played",
        temporal_scope="immediate",
        causal_role="OBSERVED",
    )
    ok, _ = validate_claim(bad_pin)
    assert not ok and not bad_pin.validated and bad_pin.validation_status == "REJECTED"

    # Invalid promotion threat: pawn on 5th rank is NOT on 7th rank.
    mid_pawn_fen = "4k3/8/8/3P4/8/8/8/4K3 w - - 0 1"
    bad_promo = ChessClaim(
        claim_id="promo:bad",
        kind="preexisting_promotion_threat",
        relation="preexisting_promotion_threat",
        roles={"pawn": {"color": "white", "piece": "pawn", "square": "d5"}},
        event_fen=mid_pawn_fen,
        root_fen=mid_pawn_fen,
        position_index=0,
        ply_index=0,
        line="played",
        temporal_scope="preexisting",
        causal_role="OBSERVED",
    )
    ok, _ = validate_claim(bad_promo)
    assert not ok and bad_promo.validation_status == "REJECTED"


def test_shared_tactic_on_both_branches_marked_incidental():
    """An identical verified tactic occurring on both played and best branches is INCIDENTAL."""
    fen = "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1"
    verified = VerifiedPack(
        pack=EvidencePack(fen, "e1e2", "fixture", 14, [Line(0, None, 14, ["e1d2"])], [Line(0, None, 14, [])]),
        played_line=["e1e2"],
        best_line=["e1d2"],
        reply_line=[],
        warnings=[],
        confidence=1.0,
    )
    roles = {
        "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
        "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
        "behind": {"color": "white", "piece": "rook", "square": "a1"},
    }
    c_played = ChessClaim("p1", "pin", "pins", roles, fen, fen, 1, 0, "played", "immediate", "OBSERVED", validated=True, validation_status="VERIFIED")
    c_best = ChessClaim("p2", "pin", "pins", roles, fen, fen, 1, 0, "best", "immediate", "OBSERVED", validated=True, validation_status="VERIFIED")
    compared, comparison = compare_branches(verified, [c_played, c_best])
    assert all(c.causal_role == "INCIDENTAL" for c in compared)
    assert set(comparison.incidental_claim_ids) == {"p1", "p2"}
    assert comparison.primary_relation == "UNKNOWN"


def test_kg7_vs_rd8_selects_promotion_blockade_as_primary_plan():
    """For preexisting d7 pawn promoting on d8, Rd8 blockade MUST become primary coaching claim."""
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    pack = EvidencePack(
        fen_before=fen,
        move_uci="g8g7",
        engine="fixture",
        depth_reached=16,
        before_lines=[
            Line(80, None, 16, ["a8d8"]),
            Line(350, None, 16, ["g8g7", "c5c8", "a8a7", "d7d8q", "f7d8", "c8d8"]),
        ],
        after_lines=[
            Line(350, None, 16, ["c5c8", "a8a7", "d7d8q", "f7d8", "c8d8"]),
        ],
    )
    verified = verify_pack(pack)
    story = build_story(verified)
    assert story.coaching_plan is not None
    primary = story.coaching_plan.primary_claim
    assert primary is not None
    assert primary.validated is True
    assert primary.relation == "blocks_promotion"
    assert primary.causal_role == "PREVENTED"
    assert primary.move_san == "Rd8"
    assert primary.roles["blocker"]["square"] == "d8"

    rendered = compose_from_plan(story.coaching_plan)
    assert rendered["headline"] == "Missed promotion blockade"
    assert "Rd8" in rendered["because"]
    assert "d8" in rendered["because"]

    # Prompt includes verified coaching_plan without leaking raw UCI strings!
    prompt = build_story_prompt(story)
    assert "blocks_promotion" in prompt
    assert "a8d8" not in prompt
