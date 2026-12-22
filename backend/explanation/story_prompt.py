"""Build a constrained phrasing request from verified evidence."""

from dataclasses import asdict
import json

from backend.evidence.knowledge import ROOT, examples_for, terms_for
from backend.evidence.types import MotifEvidence, Story
from backend.explanation.guard import required_capture_headline, only_immediate_mate_defence


def build_story_prompt(story: Story, level: str = "intermediate", *, repair: bool = False,
                       omission_hint: str | None = None) -> str:
    facts = asdict(story)
    facts.pop("best_move_story")
    facts.pop("fen_before")
    facts.pop("notes")
    facts.pop("ep_loss")
    facts.pop("move_uci")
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
            + json.dumps({key: facts[key] for key in ("type", "main", "support", "proof_line_san", "mover", "classification", "played_san", "preferred_san", "allowed_moves", "required_facts")}, ensure_ascii=False)
        )
    return (
        (ROOT / "style_guide.md").read_text(encoding="utf-8")
        + "\nReturn only a JSON object with string fields headline, because, line, lesson."
        + "\nHeadline <= 8 words, because <= 45 words, lesson <= 20 words. Rewrite facts in your own words, like a coach talking. Do not copy multiple fact sentences."
        + "\nAvoid swap, legally, capturer, static exchange, SEE, in the line, points of material, and the captured piece has no legal recapture."
        + "\nUse the precise SAN sequence in proof_line_san for line. Never introduce new squares, pieces or numbers."
        + "\nOnly use SAN moves in allowed_moves. Never use UCI. When SAN identifies the destination, avoid restating the origin and destination. Say castles for O-O or O-O-O."
        + "\nState verified facts plainly and hedge only principle claims. If a static effect is from the best alternative, mention both moves and that effect using conditional wording."
        + "\nFor UNEXPLAINED use only the played and preferred SAN and say the reason may be a few moves deep. Do not give any causal reason."
        + "\nInclude every required_facts detail in your own words. Name the main tactic or pattern using its term or an alias. For mate, group escape squares by blocking or covering piece."
        + (f"\nInclude this original-target defence detail in because: {prior_guard}" if prior_guard else "")
        + (f"\nUse exactly this verified headline: {exact_headline}." if exact_headline else "")
        + (f"\nState in because that {safe} was the only move that avoided immediate mate." if safe else "")
        + "\nUse White and Black in headline and because since the reader's colour is unknown. For mates distinguish the mating piece's square from the mated king's square."
        + "\nMake the lesson specific to the main motif or effect, using its vocabulary entry. Reserve generic advice to compare replies for UNEXPLAINED."
        + f"\nLevel: {level}\nFacts: " + json.dumps(facts, ensure_ascii=False)
        + "\nVocabulary: " + json.dumps(terms_for(story), ensure_ascii=False)
        + "\nStyle examples only (do not borrow their facts): " + json.dumps(examples_for(story), ensure_ascii=False)
    )
