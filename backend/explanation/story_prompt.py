"""Build a constrained phrasing request from verified evidence."""

from dataclasses import asdict
import json

from backend.evidence.knowledge import ROOT, examples_for, terms_for, finding_id
from backend.evidence.types import MotifEvidence, Story
from backend.explanation.guard import required_capture_headline, only_immediate_mate_defence


def build_story_prompt(story: Story, level: str = "intermediate", *, repair: bool = False,
                       omission_hint: str | None = None, draft: dict[str, str] | None = None) -> str:
    if draft is None:
        from backend.explanation.compose import compose_from_story
        draft = compose_from_story(story)
    base = "\nBase draft (preserve its verified information, improve wording only and add at most one coaching sentence): " + json.dumps(draft, ensure_ascii=False)
    facts = asdict(story)
    facts.pop("best_move_story")
    facts.pop("fen_before")
    facts.pop("notes")
    facts.pop("ep_loss")
    facts.pop("move_uci")
    facts.pop("claims", None)
    facts.pop("causal", None)
    plan = story.coaching_plan
    facts.pop("coaching_plan", None)
    if plan is not None and plan.primary_claim is not None:
        facts["coaching_plan"] = {
            "cache_version": plan.cache_version,
            "evidence_status": plan.evidence_status,
            "primary_claim": {
                "claim_id": plan.primary_claim.claim_id,
                "relation": plan.primary_claim.relation,
                "roles": plan.primary_claim.roles,
                "temporal_scope": plan.primary_claim.temporal_scope,
                "causal_role": plan.primary_claim.causal_role,
                "validation_status": plan.primary_claim.validation_status,
                "trigger_san": plan.primary_claim.move_san,
            },
            "limitations": list(plan.limitations),
        }
    for note in facts["key_line"]:
        note.pop("uci", None)
    facts["allowed_moves"] = sorted(set(story.allowed_moves.values()))
    for item in [facts["main"], *facts["support"]]:
        if item and "impact" in item:
            item["impact"].pop("ep_swing", None)
    main = story.main
    prior_guard = main.roles.get("capture_defence_fact") if isinstance(main, MotifEvidence) else None
    exact_headline = required_capture_headline(story)
    safe = only_immediate_mate_defence(main) if isinstance(main, MotifEvidence) else None
    if repair:
        return (
            "Return only a JSON object with string fields headline, because, line, lesson. "
            "Rewrite in your own words, like a coach talking. Headline max 8 words, because 45, lesson 20. "
            "Keep the exact SAN. State verified facts plainly and hedge only principles. "
            "Avoid technical language and copying facts. "
            + (f"You left out: {omission_hint}. " if omission_hint else "")
            + (f"Required defender detail: {prior_guard} " if prior_guard else "")
            + (f"Headline: {exact_headline}. " if exact_headline else "")
            + (f"Only defence: {safe}. " if safe else "")
            + "Name the main tactic using its vocabulary term or an alias. For UNEXPLAINED give no reason beyond the need to look a few moves deeper. "
            + json.dumps({key: facts[key] for key in ("type", "main", "support", "proof_line_san", "key_line", "named_line", "mover", "classification", "played_san", "preferred_san", "allowed_moves", "required_facts")}, ensure_ascii=False)
            + base
        )
    return (
        (ROOT / "style_guide.md").read_text(encoding="utf-8")
        + "\nReturn only a JSON object with string fields headline, because, line, lesson."
        + "\nHeadline <= 8 words, because <= 45 words, lesson <= 20 words. Rewrite facts in your own words, like a coach talking. Do not copy multiple fact sentences."
        + "\nAvoid swap, legally, capturer, static exchange, SEE, in the line, points of material, and the captured piece has no legal recapture."
        + "\nUse the precise SAN sequence in proof_line_san for line. Never introduce new squares, pieces or numbers."
        + "\nNarrate the verified key_line tags when describing a continuation. A move is forced only if its forced tag is true. Use named_line when present."
        + "\nOnly use SAN moves in allowed_moves. Never use UCI. When SAN identifies the destination, avoid restating the origin and destination. Say castles for O-O or O-O-O."
        + "\nFor inaccuracies, mistakes, blunders and misses, lead with the opponent’s opportunity or the advantage of the better move.\nState verified facts plainly and hedge only principle claims. If a static effect is from the best alternative, mention both moves and that effect using conditional wording."
        + "\nFor UNEXPLAINED show the verified annotated continuation and say the reason may be a few moves deep. Do not infer a causal reason."
        + "\nInclude every required_facts detail in your own words. Name the main tactic or pattern using its term or an alias. For mate, group escape squares by blocking or covering piece."
        + "\nKeep the better-move comparison and its verified effect from the base draft. Do not repeat the headline in because. Only improve the wording and optionally add one coaching sentence. Mention a better move only with its verified reason. Use takes for a capture unless the quiet-end material gain is verified."
        + (f"\nInclude this original-target defence detail in because: {prior_guard}" if prior_guard else "")
        + (f"\nUse exactly this verified headline: {exact_headline}." if exact_headline else "")
        + (f"\nState in because that {safe} was the only move that avoided immediate mate." if safe else "")
        + "\nUse White and Black in headline and because since the reader's colour is unknown. For mates distinguish the mating piece's square from the mated king's square."
        + "\nMake the lesson specific to the main motif or effect, using its vocabulary entry. Reserve generic advice to compare replies for UNEXPLAINED."
        + f"\nLevel: {level}\nFacts: " + json.dumps(facts, ensure_ascii=False)
        + "\nVocabulary: " + json.dumps([term for term in terms_for(story) if term["id"] == finding_id(story.main)], ensure_ascii=False)
        + "\nStyle examples only (do not borrow their facts): " + json.dumps(examples_for(story), ensure_ascii=False)
        + base
    )
