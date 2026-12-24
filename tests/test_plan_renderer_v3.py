"""Plan-driven renderer and sanitized prompt tests (Correction 3)."""

from __future__ import annotations

from backend.evidence.types import (
    CausalComparison,
    CausalProofRecord,
    ChessClaim,
    CoachingPlan,
    Story,
)
from backend.explanation.compose import compose_from_plan, compose_from_story
from backend.explanation.story_prompt import build_story_prompt


def _base_story(plan: CoachingPlan | None) -> Story:
    return Story(
        type="TACTICAL",
        main=None,
        support=[],
        proof_line_san=list(plan.proof_line_san) if plan else [],
        confidence=0.9,
        mover="black",
        classification="INACCURACY",
        ep_loss=0.12,
        notes=[],
        fen_before="r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33",
        move_uci="g8g7",
        played_san="Kg7",
        preferred_san="Rd8",
        allowed_moves={"g8g7": "Kg7", "a8d8": "Rd8"},
        coaching_plan=plan,
    )


def test_missing_plan_returns_conservative_insufficient_evidence():
    rendered = compose_from_story(_base_story(None))
    assert rendered["headline"] == "This move needs a closer look"
    assert "not enough verified evidence" in rendered["because"].lower()


def test_all_six_render_strategies_flow_through_compose_from_plan():
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    block_claim = ChessClaim(
        "blocks_promotion:best:0:d8",
        "blocks_promotion",
        "blocks_promotion",
        {
            "blocker": {"color": "black", "piece": "rook", "square": "d8"},
            "pawn": {"color": "white", "piece": "pawn", "square": "d7"},
        },
        fen,
        fen,
        1,
        0,
        "best",
        "immediate",
        "PREVENTED",
        move_san="Rd8",
        move_uci="a8d8",
        validated=True,
        validation_status="VERIFIED",
        fact="Kg7 leaves the d8 promotion square open; Rd8 places a rook directly on d8 and blocks the d7 pawn.",
        assertion_kind="CAUSAL_EXPLANATION",
        causal_proof_status="PROVEN",
    )

    cases = [
        ("FORCED_MOVE", "Only legal move", None),
        ("MISSED_DEFENSE", "Missed promotion blockade", block_claim),
        ("DIRECT_TACTIC", "Verified tactical sequence", block_claim),
        ("COUNTERFACTUAL_DIFFERENCE", "Key difference in the analyzed line", block_claim),
        ("POSITIONAL_OBSERVATION", "A positional difference", None),
        ("EVIDENCE_INSUFFICIENT", "This move needs a closer look", None),
    ]
    for strategy, expected_headline, primary in cases:
        plan = CoachingPlan(
            plan_id=f"plan:{strategy}",
            primary_claim=primary,
            supporting_claims=[],
            causal_comparison=None,
            preferred_san="Rd8",
            proof_line_san=["Kg7", "Rc8"],
            evidence_status="FULL",
            limitations=[],
            classification="FORCED" if strategy == "FORCED_MOVE" else "INACCURACY",
            mover="black",
            played_san="Kg7",
            render_strategy=strategy,  # type: ignore[arg-type]
            fallback_fact="Kg7 moves the king." if strategy == "POSITIONAL_OBSERVATION" else "",
        )
        out = compose_from_plan(plan)
        assert out["headline"] == expected_headline
        assert out["line"] == "Kg7 Rc8"
        assert out["because"].strip()
        assert out["lesson"].strip()


def test_build_story_prompt_excludes_legacy_untrusted_fields_and_raw_uci():
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    claim = ChessClaim(
        "blocks_promotion:best:0:d8",
        "blocks_promotion",
        "blocks_promotion",
        {
            "blocker": {"color": "black", "piece": "rook", "square": "d8"},
            "pawn": {"color": "white", "piece": "pawn", "square": "d7"},
        },
        fen,
        fen,
        1,
        0,
        "best",
        "immediate",
        "PREVENTED",
        move_san="Rd8",
        move_uci="a8d8",
        validated=True,
        validation_status="VERIFIED",
        fact="Rd8 places a rook on d8.",
        assertion_kind="CAUSAL_EXPLANATION",
        causal_proof_status="PROVEN",
        causal_proof=CausalProofRecord(
            predicate="is_square_blockaded(d8, black)",
            root_result=False,
            played_after_result=False,
            best_after_result=True,
            root_delta="CREATED_BY_MOVE",
            proof_status="PROVEN",
            root_fen=fen,
            played_move_uci="g8g7",
            best_move_uci="a8d8",
            supporting_pv_san=["Kg7", "Rc8"],
            reason="Rd8 places a rook on d8.",
        ),
    )
    plan = CoachingPlan(
        plan_id="plan:sanitized",
        primary_claim=claim,
        supporting_claims=[],
        causal_comparison=CausalComparison(fen, "g8g7", "a8d8", "PREVENTED", claim.fact),
        preferred_san="Rd8",
        proof_line_san=["Kg7", "Rc8"],
        evidence_status="FULL",
        limitations=[],
        classification="INACCURACY",
        mover="black",
        played_san="Kg7",
        render_strategy="MISSED_DEFENSE",
    )
    prompt = build_story_prompt(_base_story(plan))
    assert "CoachingPlan:" in prompt
    assert "blocks_promotion" in prompt
    assert '"main":' not in prompt
    assert '"support":' not in prompt
    assert "g8g7" not in prompt
    assert "a8d8" not in prompt
    assert fen not in prompt
