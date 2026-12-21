"""Build a constrained phrasing request from verified evidence."""

from dataclasses import asdict
import json

from backend.evidence.knowledge import ROOT, examples_for, terms_for
from backend.evidence.types import MotifEvidence, Story
from backend.explanation.guard import required_capture_headline, only_immediate_mate_defence


def build_story_prompt(story: Story, level: str = "intermediate", *, repair: bool = False) -> str:
    facts = asdict(story)
    facts.pop("best_move_story")
    facts.pop("fen_before")
    facts.pop("notes")
    facts.pop("ep_loss")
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
            "Keep the exact SAN, verified facts, and hedge positional principles. "
            "Avoid technical language and copying facts. "
            + (f"Required defender clause: {prior_guard} " if prior_guard else "")
            + (f"Headline: {exact_headline}. " if exact_headline else "")
            + (f"Only defence: {safe}. " if safe else "")
            + json.dumps({key: facts[key] for key in ("type", "main", "support", "proof_line_san", "mover", "classification", "move_uci")}, ensure_ascii=False)
        )
    return (
        (ROOT / "style_guide.md").read_text(encoding="utf-8")
        + "\nReturn only a JSON object with string fields headline, because, line, lesson."
        + "\nHeadline <= 8 words, because <= 45 words, lesson <= 20 words. Rewrite facts in your own words, like a coach talking. Do not copy multiple fact sentences."
        + "\nAvoid swap, legally, capturer, static exchange, SEE, in the line, points of material, and the captured piece has no legal recapture."
        + "\nUse the precise SAN sequence in proof_line_san for line. Never introduce new squares, pieces or numbers."
        + "\nUse hedging for STATIC and the phrase 'a deeper line' for UNEXPLAINED."
        + "\nState verified effects directly and hedge the longer-term principle. If a static effect is from the best alternative, mention both the played move and alternative in because, using conditional wording for the alternative."
        + (f"\nInclude this exact original-target defence sentence in because: {prior_guard}" if prior_guard else "")
        + (f"\nUse exactly this verified headline: {exact_headline}." if exact_headline else "")
        + (f"\nState in because that {safe} was the only move that avoided immediate mate." if safe else "")
        + "\nUse White and Black in headline and because since the reader's colour is unknown. For mates distinguish the mating piece's square from the mated king's square."
        + "\nMake the lesson specific to the main motif or effect, using its vocabulary entry. Reserve generic advice to compare replies for UNEXPLAINED."
        + f"\nLevel: {level}\nFacts: " + json.dumps(facts, ensure_ascii=False)
        + "\nVocabulary: " + json.dumps(terms_for(story), ensure_ascii=False)
        + "\nStyle examples only (do not borrow their facts): " + json.dumps(examples_for(story), ensure_ascii=False)
    )
