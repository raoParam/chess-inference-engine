"""Single plan-driven coaching renderer and guarded phrasing through existing providers.

All explanation rendering flows through `compose_from_plan(plan)`.
No relation-specific bypass or legacy `_compose_from_story_legacy()` path remains.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict
import json
from threading import Lock
from typing import Callable

from backend.evidence.types import CoachingPlan, Story
from backend.explanation.guard import failure_class, guard_verdict, normalise_moves, parse_json_object
from backend.explanation.llm_generator import ATTEMPT_VALIDATOR, LAST_ATTEMPTS, get_explanation
from backend.explanation.story_prompt import build_story_prompt

CACHE_LIMIT = 512
CACHE_VERSION = "v4"
_cache: OrderedDict = OrderedDict()
_lock = Lock()

NEGATIVE_GRADES = frozenset({"INACCURACY", "MISTAKE", "BLUNDER", "MISS"})
POSITIVE_GRADES = frozenset({"BEST", "GREAT", "BRILLIANT", "EXCELLENT", "GOOD", "BOOK"})


def _lower_lead(text: str) -> str:
    """Lowercase leading prose word (e.g. 'The ') while preserving SAN moves (Nxe5, Rd1#, O-O)."""
    if not text:
        return text
    first = text.split(" ", 1)[0]
    if first in {"The", "After", "Later,", "This", "That", "In", "Moving", "Taking", "Nothing"}:
        return text[0].lower() + text[1:]
    return text


def _clean_label(label: str) -> str:
    """Remove internal detector terminology from user-facing prose."""
    return (
        label.replace("generic mate", "checkmate")
        .replace("Generic mate", "Checkmate")
        .replace("generic_mate", "checkmate")
    )


def _append_opening_suffix(because: str, plan: CoachingPlan) -> str:
    if plan.opening_name and plan.opening_name != plan.named_line and plan.opening_name not in because:
        because += f" This is the {plan.opening_name}."
    if plan.named_line and plan.named_line not in because:
        because += f" That is the {plan.named_line}."
    return because


def compose_from_plan(plan: CoachingPlan | None) -> dict[str, str]:
    """Render coaching prose strictly from a verified CoachingPlan using 6 general strategies."""
    if plan is None:
        return {
            "headline": "This move needs a closer look",
            "because": "There is not enough verified evidence to explain this move reliably.",
            "line": "",
            "lesson": "Compare the strongest replies before choosing a move.",
        }

    primary = plan.primary_claim
    line_text = " ".join(plan.proof_line_san)
    negative = plan.classification in NEGATIVE_GRADES
    positive = plan.classification in POSITIVE_GRADES
    color = plan.mover.title()
    strategy = plan.render_strategy

    # Guard invariant: unverified tactical claims must never drive tactical/causal prose.
    if strategy in {"MISSED_DEFENSE", "DIRECT_TACTIC", "COUNTERFACTUAL_DIFFERENCE"} and (
        primary is None or not primary.validated or primary.validation_status != "VERIFIED"
    ):
        strategy = "POSITIONAL_OBSERVATION" if plan.fallback_fact else "EVIDENCE_INSUFFICIENT"
    # Final exact proof-line consistency guard when UCI proof line is recorded.
    if strategy in {"DIRECT_TACTIC", "COUNTERFACTUAL_DIFFERENCE"} and primary is not None and plan.proof_line_uci:
        from backend.evidence.causal import claim_matches_proof_line
        if not claim_matches_proof_line(primary, primary.root_fen, plan.proof_line_uci, plan.proof_line_source):
            strategy = "POSITIONAL_OBSERVATION" if plan.fallback_fact else "EVIDENCE_INSUFFICIENT"
    # Never render an UNPROVEN causal claim as a definitive assertion.
    if strategy == "DIRECT_TACTIC" and primary is not None and primary.causal_proof_status == "UNPROVEN":
        strategy = "COUNTERFACTUAL_DIFFERENCE"

    # 1. FORCED_MOVE — never blame the only legal move.
    if strategy == "FORCED_MOVE":
        if primary is not None and primary.validated and primary.relation == "mates":
            because = f"{plan.played_san} is forced; {primary.fact}"
            lesson = "When a reply is forced, look back at the earlier move that allowed it."
        else:
            because = f"{plan.played_san} is forced."
            lesson = "Look for earlier alternatives when forced into a passive reply."
        return {
            "headline": "Only legal move",
            "because": _append_opening_suffix(because, plan),
            "line": line_text,
            "lesson": lesson,
        }

    # 2. MISSED_DEFENSE — PROVEN immediate defense such as promotion-square blockade.
    if strategy == "MISSED_DEFENSE" and primary is not None and primary.validated:
        exposed_note = ""
        promo_claim = next(
            (c for c in plan.supporting_claims if c.kind in ("supports_promotion", "preexisting_promotion_threat", "promotion_threat")),
            None,
        )
        if promo_claim and promo_claim.fact:
            exposed_note = f"In the analyzed line, {promo_claim.fact} "
        headline = "Missed promotion blockade" if negative else "Blockades promotion square"
        because = f"{primary.fact} {exposed_note}".strip()
        if not negative and plan.preferred_san and plan.preferred_san == plan.played_san:
            because = primary.fact
        return {
            "headline": headline,
            "because": _append_opening_suffix(because, plan),
            "line": line_text,
            "lesson": "Stop advanced passed pawns by occupying the promotion square.",
        }

    # 3. DIRECT_TACTIC — verified board outcome (e.g. checkmate or direct motif).
    if strategy == "DIRECT_TACTIC" and primary is not None and primary.validated:
        is_later_mate = (
            primary.relation == "mates"
            and primary.line == "played"
            and not negative
            and primary.ply_index > 0
        )
        if primary.relation == "mates":
            if primary.line == "played" and not negative:
                headline = "Line leads to checkmate" if is_later_mate else f"{color} delivers checkmate"
            else:
                headline = "Missed checkmate"
            lesson = plan.verified_lesson or "Check forcing checks and escape squares on every move."
        else:
            headline = _clean_label(plan.tactic_headline) or ("Strong tactic" if positive else "Verified tactical sequence")
            lesson = plan.verified_lesson or "Verify forcing lines and captures before choosing your move."
        if primary.relation == "mates" and plan.proof_line_san:
            mating = primary.move_san or plan.proof_line_san[-1]
            raw_label = _clean_label(plan.tactic_headline).lower() if plan.tactic_headline else "mate"
            label = raw_label if raw_label not in ("", "checkmate") else "mate"
            if is_later_mate:
                parts = []
                lead_check = next(
                    (
                        c for c in plan.supporting_claims
                        if c.validated and c.line == "played" and c.ply_index == 0
                        and c.kind in ("discovered_check", "double_check") and c.fact
                    ),
                    None,
                )
                if lead_check is not None:
                    parts.append(_clean_label(lead_check.fact))
                parts.append(f"The analyzed line leads to {label} with {mating}.")
            else:
                parts = [f"{mating} is {label}."]
        else:
            parts = [_clean_label(primary.fact)]
        if plan.escape_summary and plan.escape_summary not in primary.fact:
            parts.append(plan.escape_summary)
        if plan.weak_square_note and plan.weak_square_note not in " ".join(parts):
            parts.append(plan.weak_square_note)
        because = " ".join(parts).strip()
        if negative and plan.preferred_san and plan.preferred_san != plan.played_san:
            because += " " + (plan.better_move_note or f"Better was {plan.preferred_san}.")
        return {
            "headline": headline,
            "because": _append_opening_suffix(because, plan),
            "line": line_text,
            "lesson": lesson,
        }

    # 4. COUNTERFACTUAL_DIFFERENCE — SUPPORTED / UNPROVEN PV difference (conservative wording).
    if strategy == "COUNTERFACTUAL_DIFFERENCE" and primary is not None and primary.validated:
        is_later_mate = (
            primary.relation == "mates"
            and primary.line == "played"
            and not negative
            and primary.ply_index > 0
        )
        if primary.relation == "mates" and negative:
            headline = f"{color} allows checkmate"
        elif is_later_mate:
            headline = "Line leads to checkmate"
        elif plan.tactic_headline:
            headline = _clean_label(plan.tactic_headline)
        elif positive and plan.classification in {"BEST", "GREAT", "BRILLIANT"}:
            headline = "Strong continuation"
        else:
            headline = "Key difference in the analyzed line" if negative else "Strong continuation"
        parts = []
        if plan.prior_defender_note:
            parts.append(plan.prior_defender_note.rstrip(".") + ".")
        fact = _clean_label(primary.fact)
        is_best_alt = negative and primary.line == "best" and bool(plan.preferred_san) and plan.preferred_san != plan.played_san
        # Preserve SAN casing (never lowercase Nxe5 / Bxe5 / Qxe5+).
        if primary.relation == "mates" and plan.proof_line_san:
            mating = primary.move_san or plan.proof_line_san[-1]
            raw_label = _clean_label(plan.tactic_headline) if plan.tactic_headline else "mate"
            label = raw_label if raw_label not in ("", "Checkmate", "checkmate") else "mate"
            if is_later_mate:
                lead_check = next(
                    (
                        c for c in plan.supporting_claims
                        if c.validated and c.line == "played" and c.ply_index == 0
                        and c.kind in ("discovered_check", "double_check") and c.fact
                    ),
                    None,
                )
                if lead_check is not None:
                    parts.append(_clean_label(lead_check.fact))
                parts.append(f"The analyzed line leads to {label.lower()} with {mating}.")
            else:
                prefix = f"After {plan.played_san}, " if negative and mating != plan.played_san else ""
                parts.append(f"{prefix}{mating} is {label}.")
        elif is_best_alt and not fact.startswith(("In the better line", "Better was")):
            parts.append(f"In the better line starting with {plan.preferred_san}, {_lower_lead(fact)}")
        elif fact and not fact.startswith(("In the analyzed line", "Later,", "After ")):
            parts.append(f"In the analyzed line, {_lower_lead(fact)}")
        else:
            parts.append(fact)
        if plan.escape_summary and plan.escape_summary not in " ".join(parts):
            parts.append(plan.escape_summary)
        if plan.weak_square_note and plan.weak_square_note not in " ".join(parts):
            parts.append(plan.weak_square_note)
        because = " ".join(parts).strip()
        if negative and plan.preferred_san and plan.preferred_san != plan.played_san:
            because += " " + (plan.better_move_note or f"Better was {plan.preferred_san}.")
        return {
            "headline": headline,
            "because": _append_opening_suffix(because, plan),
            "line": line_text,
            "lesson": plan.verified_lesson or "Compare the strongest replies in the analyzed line before committing.",
        }

    # 5. POSITIONAL_OBSERVATION — grounded positional/static observation.
    if strategy == "POSITIONAL_OBSERVATION" and plan.fallback_fact:
        headline = _clean_label(plan.tactic_headline) or ("A positional difference" if negative else "Solid move")
        because = _clean_label(plan.fallback_fact)
        if negative and plan.preferred_san and plan.preferred_san != plan.played_san and plan.preferred_san not in because:
            because += " " + (plan.better_move_note or f"Better was {plan.preferred_san}.")
        return {
            "headline": headline,
            "because": _append_opening_suffix(because, plan),
            "line": line_text,
            "lesson": plan.verified_lesson or "Evaluate piece activity and king safety before quiet moves.",
        }

    # 6. EVIDENCE_INSUFFICIENT — honest uncertainty (no invented reasons).
    if positive and plan.classification in {"BEST", "GREAT", "BRILLIANT", "EXCELLENT", "GOOD", "BOOK"}:
        if plan.fallback_fact:
            because = _clean_label(plan.fallback_fact)
        else:
            because = f"{plan.played_san} is well-rated, though the concrete tactical reason isn't established in the available line."
        return {
            "headline": "Strong move",
            "because": _append_opening_suffix(because, plan),
            "line": line_text,
            "lesson": "Compare the strongest replies before choosing a move.",
        }

    if plan.preferred_san and plan.preferred_san != plan.played_san:
        intro = f"{plan.played_san} is worse than {plan.preferred_san}."
        if plan.key_reply_text:
            because = f"{intro} A key continuation in the analyzed line is {plan.key_reply_text}. The exact tactical reason isn't established in the available line."
        else:
            because = f"{intro} The exact tactical reason isn't established in the available line."
    elif plan.key_reply_text:
        because = f"After {plan.played_san}, the strongest reply is {plan.key_reply_text}. The exact tactical reason isn't established in the available line."
    else:
        because = f"{color} played {plan.played_san}. The exact tactical reason isn't established in the available line."
    return {
        "headline": "This move needs a closer look",
        "because": _append_opening_suffix(because, plan),
        "line": line_text,
        "lesson": "Compare the strongest replies before choosing a move.",
    }


def compose_from_story(story: Story) -> dict[str, str]:
    """Always delegate to `compose_from_plan()` — no relation-specific bypass."""
    return compose_from_plan(story.coaching_plan)


def explain_story(
    story: Story,
    level: str = "intermediate",
    *,
    use_llm: bool = True,
    user_api_key: str | None = None,
    user_provider: str | None = None,
    provider: Callable | None = None,
    observe: Callable[[str | dict | None, bool, str], None] | None = None,
    trace: dict | None = None,
) -> tuple[dict[str, str], str]:
    """Allow one phrasing repair for format or voice, retaining verified plan facts."""
    draft = compose_from_plan(story.coaching_plan)
    plan = story.coaching_plan
    if not use_llm or plan is None:
        if trace is not None:
            trace["guard"] = {"passed": None, "reason": "Deterministic explanation; no LLM call"}
        return draft, "template"
    if plan.render_strategy == "EVIDENCE_INSUFFICIENT" and plan.classification != "BOOK":
        if trace is not None:
            trace["guard"] = {"passed": None, "reason": "Deterministic explanation; insufficient causal evidence"}
        return draft, "template"

    key = (CACHE_VERSION, plan.plan_id, plan.evidence_status, level, user_provider or "")
    fingerprint = json.dumps(asdict(plan), sort_keys=True, ensure_ascii=False)
    with _lock:
        cached = _cache.get(key)
        if trace is None and observe is None and cached and cached[0] == fingerprint:
            _cache.move_to_end(key)
            return dict(cached[1]), "llm"

    prompt = build_story_prompt(story, level, draft=draft)
    passed = False
    data = None
    for attempt in range(2):
        LAST_ATTEMPTS.set(None)
        provider_error = None

        def validate(raw):
            parsed = normalise_moves(parse_json_object(raw), story)
            return guard_verdict(parsed if parsed is not None else raw, story)

        validator_token = ATTEMPT_VALIDATOR.set(validate)
        try:
            output = (provider or get_explanation)(prompt, user_api_key=user_api_key, user_provider=user_provider)
        except Exception as error:
            provider_error = type(error).__name__ + ": " + str(error)
            output = None
        finally:
            ATTEMPT_VALIDATOR.reset(validator_token)

        data = normalise_moves(parse_json_object(output), story)
        passed, reason = guard_verdict(data if data is not None else output, story)
        provider_attempts = LAST_ATTEMPTS.get() or []
        if output is None:
            reason = "Provider failure: " + (
                provider_error
                or "; ".join(f"{item['provider']}/{item['model']}: {item['error_class']} ({item['message']})" for item in provider_attempts)
                or "Explanation provider returned an empty result"
            )
        if trace is not None:
            trace["prompt"] = prompt
            trace["raw_llm_output"] = output
            trace["guard"] = {"passed": passed, "reason": reason}
            trace.setdefault("llm_attempts", []).extend(
                provider_attempts or [{
                    "provider": "custom", "model": None, "http_status": None,
                    "error_class": "ProviderError" if output is None else None,
                    "retry_after": None, "elapsed_ms": None, "prompt_chars": len(prompt),
                    "message": reason if output is None else "",
                }]
            )
            trace.setdefault("llm_guard_attempts", []).append({"raw_output": output, "guard": trace["guard"]})
        if observe is not None:
            observe(output, passed, reason)
        category = failure_class(reason)
        if output is None or passed or category not in {"FORMAT", "VOICE", "OMISSION"} or attempt == 1:
            break
        prompt = build_story_prompt(story, level, repair=True, draft=draft,
                                    omission_hint=reason if category == "OMISSION" else None)

    if passed and data is not None:
        with _lock:
            _cache[key] = (fingerprint, data)
            _cache.move_to_end(key)
            if len(_cache) > CACHE_LIMIT:
                _cache.popitem(last=False)
        return dict(data), "llm"
    return draft, "template"
