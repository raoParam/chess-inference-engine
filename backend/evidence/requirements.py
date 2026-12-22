"""Required coaching details derived from verified story findings."""

import re

from backend.evidence.knowledge import terms_for
from backend.evidence.types import MotifEvidence, MoveEffect, RequiredFact, Story

ESCAPE = re.compile(r"^([a-h][1-8]) is (blocked|covered) by (.+)\.$")
PIECES = re.compile(r"\b(king|queen|rook|bishop|knight|pawn)\b")
POSITIVE = {"BEST", "GREAT", "BRILLIANT", "EXCELLENT", "GOOD", "BOOK"}


def mate_escapes(finding: MotifEvidence) -> list[tuple[str, str, list[str]]]:
    escapes = []
    for fact in finding.works_because:
        match = ESCAPE.match(fact)
        if match:
            square, relation, detail = match.groups()
            pieces = PIECES.findall(detail.replace("king's own", "own"))
            escapes.append((square, relation, pieces))
    return escapes


def _effect_requirement(effect: MoveEffect, san: str) -> RequiredFact:
    anchors = {
        "develops_piece": ["develop", "bring", "activate"],
        "castles": ["castle", "castling"],
        "attacks_piece_or_pawn": ["attack", "threaten", "target"],
        "opens_line_for_bishop_or_rook": ["open", "free"],
        "takes_center_square": ["central", "centre", "center"],
        "defends_loose_piece": ["defend", "protect", "guard"],
        "creates_passed_pawn": ["passed pawn"],
        "creates_doubled_or_isolated_pawn": ["doubled", "isolated"],
        "loses_castling_rights": ["castling rights", "castling"],
        "blocks_own_piece": ["block", "restrict"],
    }[effect.effect_id]
    groups = [[san], anchors]
    groups += [[piece] for piece in PIECES.findall(effect.fact)]
    groups += [[square] for square in re.findall(r"\b[a-h][1-8]\b", effect.fact.split(" ", 1)[1])]
    return RequiredFact(effect.fact, groups)


def required_facts_for(story: Story) -> list[RequiredFact]:
    main = story.main
    required = []
    if isinstance(main, MotifEvidence):
        term = next(iter(terms_for(story)), None)
        if term:
            required.append(RequiredFact(
                f"Name the tactic {term['term']}", [[term["term"], *term.get("aliases", [])]], "prose"
            ))
        defender = main.roles.get("prior_defender")
        target = main.roles.get("captured_square")
        if defender and target:
            required.append(RequiredFact(main.roles["capture_defence_fact"],
                [[defender["piece"]], [defender["square"]], [target],
                 ["guard", "defend", "protect", "cover"]], "clause"))
        for square, relation, pieces in mate_escapes(main):
            verbs = ["block", "occup", "own"] if relation == "blocked" else ["cover", "guard", "control", "attack", "protect"]
            required.append(RequiredFact(f"{square} is {relation} by {' or '.join(pieces)}",
                                         [[square], pieces, verbs], "clause"))
    if story.type == "STATIC" and story.classification in POSITIVE and isinstance(main, MoveEffect):
        required.append(_effect_requirement(main, main.fact.split(" ", 1)[0]))
    if story.type == "STATIC" and story.classification not in POSITIVE:
        effects = [effect for effect in [main, *story.support]
                   if isinstance(effect, MoveEffect) and effect.line == "best"]
        if story.preferred_san and story.preferred_san != story.played_san:
            required.append(RequiredFact(
                f"Compare {story.played_san} with {story.preferred_san}",
                [[story.played_san], [story.preferred_san]]))
        for effect in effects:
            required.append(_effect_requirement(effect, story.preferred_san))
        if isinstance(main, MoveEffect) and main.line == "played" and main.weight < 0:
            required.append(_effect_requirement(main, story.played_san))
    return required
