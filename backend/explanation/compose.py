"""Deterministic coaching fallback and guarded phrasing through existing providers."""

from collections import OrderedDict
from dataclasses import asdict
import json
import chess
from threading import Lock
from typing import Callable

from backend.evidence.knowledge import finding_id, terms_for
from backend.evidence.types import MotifEvidence, MoveEffect, Story
from backend.explanation.guard import FORMAT_FAILURES, VOICE_FAILURES, guard_verdict, only_immediate_mate_defence, parse_json_object
from backend.explanation.llm_generator import get_explanation
from backend.explanation.story_prompt import build_story_prompt

CACHE_LIMIT = 512
_cache: OrderedDict = OrderedDict()
_lock = Lock()


def compose_from_story(story: Story) -> dict[str, str]:
    """Phrase the main finding and show its exact verified SAN line."""
    term = next(iter(terms_for(story)), None)
    color = story.mover.title()
    lesson = term["lesson"] if term else "Inspect the destination square before your next quiet move."
    if story.type == "TACTICAL":
        finding = story.main
        assert isinstance(finding, MotifEvidence)
        headline = term["term"] if term else "A tactical opportunity"
        because = (term["say_it_like"][0] if term else "{fact}").format(fact=finding.fact)
        if finding.motif_id in {"hanging_piece", "bad_exchange"} and finding.roles.get("capture_defence_fact"):
            because = finding.roles["capture_defence_fact"].rstrip(".") + ", so " + because
        if finding.impact.mate_in is not None and finding.motif_id.endswith("_mate"):
            label = term["term"] if term else "Checkmate"
            winner = color if finding.side == "mover" else ("Black" if color == "White" else "White")
            headline = f"{winner} delivers checkmate" if finding.side == "mover" else f"{color} allows checkmate"
            because = f"{label}: the king on {finding.roles['king']} has no escape. " + " ".join(finding.works_because[:2])
            chain = finding.roles.get("sacrifice_chain", [])
            if chain and finding.motif_id == "legal_mate":
                because = f"Taking the {chain[0]['captured']} allows {label}. The king on {finding.roles['king']} has no escape. " + " ".join(finding.works_because[:2])
            safe = only_immediate_mate_defence(finding)
            if safe:
                because += f" {safe} was the only move that avoided immediate mate."
        if finding.motif_id == "hanging_piece":
            owner = color if finding.side == "mover" else ("Black" if color == "White" else "White")
            headline = f"{owner} loses the {finding.pieces[0]}"
        elif finding.motif_id == "missed_capture":
            headline = "A winning capture was available"
        elif finding.motif_id == "fork":
            headline = "A fork wins material"
            because = finding.works_because[0] + " "
            if finding.roles.get("king_must_move"):
                because += "The king has to move. "
            because += finding.works_because[-1]
    elif story.type == "STATIC":
        headline = term["term"] if term else "A positional difference"
        because = story.main.fact
        if isinstance(story.main, MoveEffect):
            effects = [story.main, *story.support]
            recommendation = story.classification not in {"BEST", "GREAT", "BRILLIANT", "GOOD", "EXCELLENT", "BOOK"}
            sentences = []
            for effect in effects:
                fact = effect.fact
                if recommendation and effect.line == "best":
                    san, verb, rest = fact.split(" ", 2)
                    base_verb = {"occupies": "occupy", "castles,": "castle,"}.get(verb, verb.removesuffix("s"))
                    fact = f"{san} would {base_verb} {rest}"
                if sentences and effect.line == effects[0].line and fact.split(" ", 1)[0] == sentences[-1].split(" ", 1)[0] and not recommendation:
                    sentences[-1] = sentences[-1].rstrip(".") + " and " + fact.split(" ", 1)[1]
                else:
                    sentences.append(fact)
            because = " ".join(sentences)
            if recommendation and all(effect.line == "best" for effect in effects):
                board = chess.Board(story.fen_before)
                played = board.san(chess.Move.from_uci(story.move_uci))
                because += f" {played} misses that opportunity."
            principle = term["why_it_works"] if term else "This may affect piece activity."
            because += " " + principle
    elif story.type == "UNEXPLAINED":
        headline = "This move needs a closer look"
        because = "A deeper line may explain the change in the position."
        lesson = "Compare the strongest replies before choosing a move."
    else:
        headline = f"{color} finds a good move" if story.classification in {"BEST", "GREAT", "BRILLIANT"} else "The position continues"
        because = "The shown continuation gives no clear reason to single out."
    return {"headline": headline, "because": because, "line": " ".join(story.proof_line_san), "lesson": lesson}


def explain_story(story: Story, level: str = "intermediate", *, use_llm: bool = True,
                  user_api_key: str | None = None, user_provider: str | None = None,
                  provider: Callable | None = None,
                  observe: Callable[[str | dict | None, bool, str], None] | None = None) -> tuple[dict[str, str], str]:
    """Allow one phrasing repair for format or voice, retaining the verified facts."""
    if not use_llm:
        return compose_from_story(story), "template"
    key = (story.fen_before, story.move_uci, story.type, finding_id(story.main), level)
    fingerprint = json.dumps(asdict(story), sort_keys=True, ensure_ascii=False)
    with _lock:
        cached = _cache.get(key)
        if observe is None and cached and cached[0] == fingerprint:
            _cache.move_to_end(key)
            return dict(cached[1]), "llm"
    prompt = build_story_prompt(story, level)
    for attempt in range(2):
        try:
            output = (provider or get_explanation)(prompt, user_api_key=user_api_key, user_provider=user_provider)
        except Exception:
            output = None
        passed, reason = guard_verdict(output, story)
        if observe is not None:
            observe(output, passed, reason)
        if passed or reason not in FORMAT_FAILURES | VOICE_FAILURES or attempt == 1:
            break
        prompt = build_story_prompt(story, level, repair=True)
    if passed:
        result = parse_json_object(output)
        with _lock:
            _cache[key] = (fingerprint, result)
            _cache.move_to_end(key)
            if len(_cache) > CACHE_LIMIT:
                _cache.popitem(last=False)
        return dict(result), "llm"
    return compose_from_story(story), "template"
