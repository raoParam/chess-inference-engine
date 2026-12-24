"""Build a sanitized phrasing prompt containing ONLY verified CoachingPlan facts.

Removes untrusted legacy `main`, `support`, raw FEN, and raw UCI strings so the
LLM acts strictly as a paraphraser of verified claims rather than a chess fact
generator.
"""

from __future__ import annotations

import json

from backend.evidence.knowledge import ROOT, examples_for, terms_for
from backend.evidence.types import ChessClaim, Story


def _sanitize_claim(claim: ChessClaim | None) -> dict | None:
    if claim is None or not claim.validated:
        return None
    payload: dict = {
        "claim_id": claim.claim_id,
        "relation": claim.relation,
        "roles": claim.roles,
        "temporal_scope": claim.temporal_scope,
        "causal_role": claim.causal_role,
        "assertion_kind": claim.assertion_kind,
        "evidence_level": claim.evidence_level,
        "causal_proof_status": claim.causal_proof_status,
        "validation_status": claim.validation_status,
        "trigger_san": claim.move_san,
        "fact": claim.fact,
    }
    if claim.causal_proof is not None:
        payload["proof"] = {
            "predicate": claim.causal_proof.predicate,
            "root_result": claim.causal_proof.root_result,
            "played_after_result": claim.causal_proof.played_after_result,
            "best_after_result": claim.causal_proof.best_after_result,
            "root_delta": claim.causal_proof.root_delta,
            "proof_status": claim.causal_proof.proof_status,
            "reason": claim.causal_proof.reason,
        }
    return payload


def build_story_prompt(
    story: Story,
    level: str = "intermediate",
    *,
    repair: bool = False,
    omission_hint: str | None = None,
    draft: dict[str, str] | None = None,
) -> str:
    if draft is None:
        from backend.explanation.compose import compose_from_plan
        draft = compose_from_plan(story.coaching_plan)

    plan = story.coaching_plan
    primary_claim = _sanitize_claim(plan.primary_claim) if plan else None
    supporting_claims = [
        sc for sc in (_sanitize_claim(c) for c in (plan.supporting_claims if plan else []))
        if sc is not None
    ]
    sanitized_plan = {
        "cache_version": plan.cache_version if plan else "v4",
        "render_strategy": plan.render_strategy if plan else "EVIDENCE_INSUFFICIENT",
        "evidence_status": plan.evidence_status if plan else "PARTIAL",
        "classification": plan.classification if plan else story.classification,
        "mover": plan.mover if plan else story.mover,
        "played_san": plan.played_san if plan else story.played_san,
        "preferred_san": plan.preferred_san if plan else story.preferred_san,
        "proof_line_san": list(plan.proof_line_san) if plan else list(story.proof_line_san),
        "primary_claim": primary_claim,
        "supporting_claims": supporting_claims,
        "limitations": list(plan.limitations) if plan else [],
        "allowed_moves": sorted(set(story.allowed_moves.values())),
    }
    if plan and plan.fallback_fact and primary_claim is None:
        sanitized_plan["verified_observation"] = plan.fallback_fact
    if plan and plan.opening_name:
        sanitized_plan["opening_name"] = plan.opening_name
    if plan and plan.named_line:
        sanitized_plan["named_line"] = plan.named_line

    base = (
        "\nBase draft (preserve its verified information, improve wording only): "
        + json.dumps(draft, ensure_ascii=False)
    )
    if repair:
        return (
            "Return only a JSON object with string fields headline, because, line, lesson. "
            "Rewrite in your own words strictly from the sanitized CoachingPlan facts. Headline max 8 words, because 45, lesson 20. "
            "Never invent squares, pieces, colors, pins, forks, or causal certainty. "
            + (f"You left out: {omission_hint}. " if omission_hint else "")
            + "\nPlan: " + json.dumps(sanitized_plan, ensure_ascii=False)
            + base
        )
    return (
        (ROOT / "style_guide.md").read_text(encoding="utf-8")
        + "\nReturn only a JSON object with string fields headline, because, line, lesson."
        + "\nHeadline <= 8 words, because <= 45 words, lesson <= 20 words."
        + "\nParaphrase strictly from the sanitized CoachingPlan JSON. Do NOT add new chess relationships, squares, pieces, or causal claims."
        + "\nUse the precise SAN sequence in proof_line_san for line. Never use UCI or FEN."
        + "\nFor SUPPORTED or UNPROVEN claims, describe only what happens in the analyzed line without claiming certainty."
        + f"\nLevel: {level}"
        + "\nCoachingPlan: " + json.dumps(sanitized_plan, ensure_ascii=False)
        + "\nVocabulary: " + json.dumps(terms_for(story), ensure_ascii=False)
        + "\nStyle examples only (do not borrow their facts): " + json.dumps(examples_for(story), ensure_ascii=False)
        + base
    )
