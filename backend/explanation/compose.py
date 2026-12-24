"""Deterministic coaching fallback and guarded phrasing through existing providers."""

from collections import OrderedDict
from dataclasses import asdict
import json
import re
from threading import Lock
from typing import Callable

from backend.evidence.annotate import narrate_line
from backend.evidence.knowledge import finding_id, terms_for
from backend.evidence.requirements import mate_escapes, POSITIVE
from backend.evidence.types import CoachingPlan, MotifEvidence, MoveEffect, Story
from backend.explanation.guard import failure_class, guard_verdict, only_immediate_mate_defence, normalise_moves, parse_json_object
from backend.explanation.llm_generator import get_explanation, LAST_ATTEMPTS, ATTEMPT_VALIDATOR
from backend.explanation.story_prompt import build_story_prompt

CACHE_LIMIT = 512
CACHE_VERSION = "v3"
_cache: OrderedDict = OrderedDict()
_lock = Lock()


def _join(items: list[str]) -> str:
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else items[0]


def _escape_text(finding: MotifEvidence) -> str:
    """Group blocked and covered flights in two clauses."""
    blocked: dict[str, list[str]] = {}
    covered: dict[str, list[str]] = {}
    for square, relation, pieces in mate_escapes(finding):
        if pieces:
            groups = blocked if relation == "blocked" else covered
            groups.setdefault(pieces[0], []).append(square)
    king = f"The king on {finding.roles['king']}"
    if finding.roles.get("weak_square_cause"):
        # A prior-square explanation and better move also need room.
        blocked_text = ", ".join(
            f"{_join(squares)} ({'own ' if index == 0 else ''}{piece}{'s' if len(squares) > 1 else ''})"
            for index, (piece, squares) in enumerate(blocked.items())
        ) + " blocked" if blocked else ""
        covered_text = ""
        if covered:
            fragments = []
            for index, (piece, squares) in enumerate(covered.items()):
                guard_squares = set(re.findall(rf"\b{piece} on ([a-h][1-8])", " ".join(finding.works_because)))
                label = piece + ("s" if len(guard_squares) > 1 else "")
                fragments.append(f"{_join(squares)} {'covered ' if index == 0 else ''}by the {label}")
            covered_text = ", ".join(fragments)
        return king + " has " + ", with ".join(filter(None, (blocked_text, covered_text))) + "."
    clauses = []
    if blocked:
        labels = [f"{piece}{'s' if len(squares) > 1 else ''} on {_join(squares)}"
                  for piece, squares in blocked.items()]
        clauses.append(f"is blocked by its own {_join(labels)}")
    if covered:
        labels = [f"{piece} attacks on {_join(squares)}" for piece, squares in covered.items()]
        clauses.append("has exits covered by " + _join(labels))
    if not clauses:
        return f"{king} has no escape."
    return king + " " + " and ".join(clauses) + "."


def _effect_body(effect: MoveEffect) -> str:
    return effect.fact.split(" ", 1)[1].rstrip(".")


def _better_move(story: Story) -> str:
    if not story.preferred_san or story.preferred_san == story.played_san:
        return ""
    prefix = f"Better was {story.preferred_san}"
    if isinstance(story.main, MotifEvidence) and only_immediate_mate_defence(story.main) == story.preferred_san:
        return prefix + ": the only move that avoided immediate mate."
    best = story.best_move_story
    if best is None:
        return ""
    if isinstance(best.main, MoveEffect):
        effects = [best.main]
        # Include the two selected comparison effects only when both were part of the static story.
        if isinstance(story.main, MoveEffect) and story.main.line == "best":
            effects += [item for item in story.support if isinstance(item, MoveEffect) and item.line == "best"]
        return prefix + ": " + " and ".join(_effect_body(effect) for effect in effects) + "."
    if isinstance(best.main, MotifEvidence) and best.main.certainty >= .9:
        if best.main.impact.mate_in is not None and best.proof_line_san:
            mating = best.proof_line_san[-1]
            return prefix + (": delivers mate." if mating == story.preferred_san else f": leads to {mating}.")
        fact = best.main.fact.rstrip(".")
        if fact.startswith(story.preferred_san + " "):
            body = fact.split(" ", 1)[1].replace("would have won", "wins").replace("would win", "wins")
            return prefix + ": it " + body + "."
        # The selected tactic is verified by the alternative's replay.
        return prefix + ": " + fact + "."
    return ""


def compose_from_plan(plan: CoachingPlan, *, story: Story | None = None) -> dict[str, str]:
    """Authoritative renderer consuming CoachingPlan primary_claim & causal_comparison."""
    primary = plan.primary_claim
    if primary is not None and primary.validated and primary.relation == "blocks_promotion":
        negative = plan.classification in {"INACCURACY", "MISTAKE", "BLUNDER", "MISS"}
        promo_sq = primary.roles.get("pawn", {}).get("square", "")
        headline = "Missed promotion blockade" if negative else "Blockades promotion square"
        exposed_note = ""
        if plan.supporting_claims:
            promo_claim = next(
                (c for c in plan.supporting_claims if c.kind in ("supports_promotion", "preexisting_promotion_threat", "promotion_threat")),
                None,
            )
            if promo_claim and promo_claim.fact:
                exposed_note = f"After {plan.played_san}, {promo_claim.fact} " if negative else ""
        because = f"{exposed_note}Better was {plan.preferred_san}: {primary.fact}" if negative and plan.preferred_san else primary.fact
        if not promo_sq:
            lesson = "Blockade dangerous passed pawns on their promotion square."
        else:
            lesson = "Stop advanced passed pawns by occupying the promotion square."
        return {
            "headline": headline,
            "because": because.strip(),
            "line": " ".join(plan.proof_line_san),
            "lesson": lesson,
        }
    if story is None:
        if primary is None or primary.causal_role in ("UNKNOWN", "OBSERVED"):
            return {
                "headline": "This move needs a closer look",
                "because": f"{plan.mover.title()} played {plan.played_san}. The reason may be a few moves deep.",
                "line": " ".join(plan.proof_line_san),
                "lesson": "Compare the strongest replies before choosing a move.",
            }
        return {
            "headline": "Verified tactical reason",
            "because": primary.fact,
            "line": " ".join(plan.proof_line_san),
            "lesson": "Verify the key threat before choosing your move.",
        }
    return _compose_from_story_legacy(story)


def compose_from_story(story: Story) -> dict[str, str]:
    """Delegate to plan-driven composition when a verified CoachingPlan is present."""
    if story.coaching_plan is not None:
        plan_primary = story.coaching_plan.primary_claim
        if plan_primary is not None and plan_primary.validated and plan_primary.relation == "blocks_promotion":
            return compose_from_plan(story.coaching_plan, story=story)
    return _compose_from_story_legacy(story)


def _compose_from_story_legacy(story: Story) -> dict[str, str]:
    """Give a verified coaching explanation and, for a mistake, an alternative."""
    term = next((term for term in terms_for(story) if term["id"] == finding_id(story.main)), None)
    color = story.mover.title()
    negative = story.classification in {"INACCURACY", "MISTAKE", "BLUNDER", "MISS"}
    lesson = term["lesson"] if term else "Inspect the destination square before your next quiet move."
    if story.type == "TACTICAL":
        finding = story.main
        assert isinstance(finding, MotifEvidence)
        headline = term["term"] if term else "A tactical opportunity"
        because = finding.fact
        if finding.motif_id in {"hanging_piece", "bad_exchange"} and finding.roles.get("capture_defence_fact"):
            because = finding.roles["capture_defence_fact"].rstrip(".") + ", so " + because
        if finding.impact.mate_in is not None and finding.roles.get("king"):
            label = term["term"] if term else "Checkmate"
            if finding.motif_id in {"generic_mate", "mate_against", "mate_played", "missed_mate"}:
                label = "mate"
            elif finding.motif_id in {"smothered_mate", "back_rank_mate", "ladder_mate", "corridor_mate"}:
                label = label.lower()
            mating = story.proof_line_san[-1]
            winner = color if finding.side == "mover" else ("Black" if color == "White" else "White")
            if story.classification == "FORCED" and finding.side != "mover":
                headline = "Only legal move"
                because = f"{story.played_san} is forced; {mating} is {label}. " + _escape_text(finding)
            else:
                headline = f"{winner} delivers checkmate" if finding.side == "mover" else f"{color} allows checkmate"
                if negative and finding.line == "best":
                    headline = "Missed checkmate"
                    because = f"{mating} is {label}, which {story.played_san} misses. " + _escape_text(finding)
                else:
                    after = f"After {story.played_san}, " if negative and mating != story.played_san else ""
                    because = f"{after}{mating} is {label}. " + _escape_text(finding)
        elif finding.motif_id == "hanging_piece":
            owner = color if finding.side == "mover" else ("Black" if color == "White" else "White")
            headline = f"{owner} hangs the {finding.pieces[0]}"
        elif finding.motif_id == "missed_capture":
            headline = "Missed capture"
            because = finding.fact + f" {story.played_san} misses that capture."
        elif finding.motif_id == "fork":
            headline = "A fork wins material"
            because = finding.works_because[0] + " "
            if finding.roles.get("king_must_move"):
                because += "The king has to move. "
            because += next((fact for fact in reversed(finding.works_because) if "wins" in fact), finding.fact)
        if finding.motif_id in {"forcing_attack", "sacrificial_fork", "king_hunt"}:
            headline = {"forcing_attack": "Forcing attack", "sacrificial_fork": "Sacrificial fork", "king_hunt": "King hunt"}[finding.motif_id]
            attack_notes = story.key_line[1:5] if finding.motif_id in {"forcing_attack", "sacrificial_fork"} else story.key_line[1:7]
            because = f"{story.played_san} allows the {story.named_line}. " if story.named_line else f"After {story.played_san}, "
            because += " ".join(note.san for note in attack_notes) + " chases the king."
            exposed = next((item for item in [finding, *story.support] if isinstance(item, MotifEvidence) and item.motif_id in {"exposed_king", "king_hunt"}), None)
            if exposed:
                because += " " + exposed.fact
            lesson = "Watch for sacrifices that draw the king away from shelter."
        if finding.roles.get("weak_square_cause"):
            because += " " + finding.roles["weak_square_cause"]
    elif story.type == "STATIC":
        headline = term["term"] if term else "A positional difference"
        if isinstance(story.main, MoveEffect):
            effects = [story.main, *story.support]
            if negative:
                played_effects = [effect for effect in effects if isinstance(effect, MoveEffect) and effect.line == "played"]
                because = ""
                if played_effects:
                    because = " ".join(effect.fact for effect in played_effects)
                    if story.main.effect_id == "opens_line_to_own_king" and story.key_line and story.key_line[0].tags.get("capture"):
                        because = because.replace(story.played_san + " opens", story.played_san + " takes the " + story.key_line[0].tags["capture"] + " but opens", 1)
                    hunt = next((item for item in story.support if isinstance(item, MotifEvidence) and item.motif_id == "king_hunt"), None)
                    if hunt:
                        because += " " + " ".join(note.san for note in story.key_line[1:7]) + " chases the king to " + hunt.roles["king_square"] + "."
                else:
                    because += f" {color} played {story.played_san}."
                if any(effect.effect_id == "loses_castling_rights" for effect in played_effects):
                    because += " Without castling, the king may stay exposed in the middle."
            else:
                because = f"{story.played_san} " + " and ".join(_effect_body(effect) for effect in effects if isinstance(effect, MoveEffect)) + "."
        else:
            because = f"After {story.played_san}, " + story.main.fact[0].lower() + story.main.fact[1:]
    elif story.type == "UNEXPLAINED":
        headline = "This move needs a closer look"
        reply = narrate_line(story.key_line[1:])
        because = f"After {story.played_san}, the strongest reply is {reply}. The reason may be a few moves deep." if reply else f"{color} played {story.played_san}. The reason may be a few moves deep."
        lesson = "Compare the strongest replies before choosing a move."
    else:
        headline = f"{color} finds a good move" if story.classification in {"BEST", "GREAT", "BRILLIANT"} else "The position continues"
        because = f"{color} played {story.played_san}."
    if story.opening_name and story.opening_name != story.named_line:
        because += f" This is the {story.opening_name}."
    if story.named_line and story.named_line not in because:
        because += f" That is the {story.named_line}."
    if negative:
        better = _better_move(story) if story.type != "UNEXPLAINED" else ""
        if better and better not in because:
            because += " " + better
    if headline.casefold() in because.casefold():
        headline = "A move worth studying"
    return {"headline": headline, "because": because, "line": " ".join(story.proof_line_san), "lesson": lesson}


def explain_story(story: Story, level: str = "intermediate", *, use_llm: bool = True,
                  user_api_key: str | None = None, user_provider: str | None = None,
    provider: Callable | None = None,
                  observe: Callable[[str | dict | None, bool, str], None] | None = None,
                  trace: dict | None = None) -> tuple[dict[str, str], str]:
    """Allow one phrasing repair for format or voice, retaining the verified facts."""
    draft = compose_from_story(story)
    if not use_llm or story.type == "UNEXPLAINED":
        if trace is not None:
            trace["guard"] = {"passed": None, "reason": "Deterministic explanation; no LLM call"}
        return draft, "template"
    plan_id = story.coaching_plan.plan_id if story.coaching_plan else ""
    key = (CACHE_VERSION, plan_id, story.fen_before, story.move_uci, story.type, finding_id(story.main), level, user_provider or "")
    fingerprint = json.dumps(asdict(story), sort_keys=True, ensure_ascii=False)
    with _lock:
        cached = _cache.get(key)
        if trace is None and observe is None and cached and cached[0] == fingerprint:
            _cache.move_to_end(key)
            return dict(cached[1]), "llm"
    prompt = build_story_prompt(story, level, draft=draft)
    for attempt in range(2):
        LAST_ATTEMPTS.set(None)
        provider_error = None
        def validate(raw):
            data = normalise_moves(parse_json_object(raw), story)
            return guard_verdict(data if data is not None else raw, story)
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
            reason = "Provider failure: " + (provider_error or "; ".join(f"{item['provider']}/{item['model']}: {item['error_class']} ({item['message']})" for item in provider_attempts) or "Explanation provider returned an empty result")
        if trace is not None:
            trace["prompt"] = prompt
            trace["raw_llm_output"] = output
            trace["guard"] = {"passed": passed, "reason": reason}
            trace.setdefault("llm_attempts", []).extend(provider_attempts or [{"provider": "custom", "model": None, "http_status": None, "error_class": "ProviderError" if output is None else None, "retry_after": None, "elapsed_ms": None, "prompt_chars": len(prompt), "message": reason if output is None else ""}])
            trace.setdefault("llm_guard_attempts", []).append({"raw_output": output, "guard": trace["guard"]})
        if observe is not None:
            observe(output, passed, reason)
        category = failure_class(reason)
        if output is None or passed or category not in {"FORMAT", "VOICE", "OMISSION"} or attempt == 1:
            break
        prompt = build_story_prompt(story, level, repair=True, draft=draft,
                                    omission_hint=reason if category == "OMISSION" else None)
    if passed:
        result = data
        with _lock:
            _cache[key] = (fingerprint, result)
            _cache.move_to_end(key)
            if len(_cache) > CACHE_LIMIT:
                _cache.popitem(last=False)
        return dict(result), "llm"
    return draft, "template"
