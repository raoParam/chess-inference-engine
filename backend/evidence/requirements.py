"""Required coaching details derived from verified story findings."""

import re

from backend.evidence.knowledge import finding_id, terms_for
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
        "pressure_on_weak_pawn": ["aim", "attack", "pressure", "target"],
        "activates_piece": ["room", "scope", "activate", "free"],
        "wins_material": ["win", "take", "capture"],
        "escapes_check": ["check", "escape"],
        "opens_line_to_own_king": ["open"],
        "keeps_king_cover": ["shield", "cover", "shelter", "protect", "guard"],
    }[effect.effect_id]
    groups = [[san], anchors]
    groups += [[piece] for piece in PIECES.findall(effect.fact)]
    groups += [[square] for square in re.findall(r"\b[a-h][1-8]\b", effect.fact.split(" ", 1)[1])]
    return RequiredFact(effect.fact, groups)


def required_facts_for(story: Story) -> list[RequiredFact]:
    main = story.main
    required = []
    if story.opening_name and story.opening_name != story.named_line:
        required.append(RequiredFact(f"Name the opening {story.opening_name}", [[story.opening_name]], "prose"))
    if story.named_line:
        required.append(RequiredFact(f"Name the opening line {story.named_line}", [[story.named_line]], "prose"))
    if isinstance(main, MotifEvidence):
        term = next((term for term in terms_for(story) if term["id"] == finding_id(main)), None)
        if term:
            required.append(RequiredFact(
                f"Name the tactic {term['term']}", [[term["term"], *term.get("aliases", []), *([story.named_line] if story.named_line and main.motif_id in {"forcing_attack", "sacrificial_fork"} else [])]], "prose"
            ))
        if main.motif_id in {"forcing_attack", "sacrificial_fork"}:
            attack_notes = story.key_line[main.ply_index:main.ply_index + 4]
            for note in attack_notes:
                if any(tag in note.tags for tag in ("sacrifice", "check", "king_displaced")):
                    required.append(RequiredFact(f"Include {note.san} in the attacking sequence", [[note.san]]))
        defender = main.roles.get("prior_defender")
        target = main.roles.get("captured_square")
        if defender and target:
            required.append(RequiredFact(main.roles["capture_defence_fact"],
                [[defender["piece"]], [defender["square"]], [target],
                 ["guard", "defend", "protect", "cover"]], "clause"))
        weak = main.roles.get("weak_square")
        if weak:
            groups = [[weak["square"]], ["attack", "target"]]
            groups += [[piece] for piece in dict.fromkeys(weak["attackers"] + weak["defenders"])]
            groups.append(["defend", "guard", "protect"] if weak["defenders"] else ["no defender", "undefended"])
            required.append(RequiredFact(main.roles["weak_square_cause"], groups, "clause"))
        for square, relation, pieces in mate_escapes(main):
            verbs = ["block", "occup", "own"] if relation == "blocked" else ["cover", "guard", "control", "attack", "protect"]
            required.append(RequiredFact(f"{square} is {relation} by {' or '.join(pieces)}",
                                         [[square], pieces, verbs], "clause"))
    if story.type == "STATIC" and story.classification in POSITIVE and isinstance(main, MoveEffect):
        for effect in [main, *story.support]:
            if isinstance(effect, MoveEffect):
                required.append(_effect_requirement(effect, effect.fact.split(" ", 1)[0]))
    if story.type == "STATIC" and story.classification not in POSITIVE:
        effects = [effect for effect in [main, *story.support]
                   if isinstance(effect, MoveEffect) and effect.line == "best"]
        if story.preferred_san and story.preferred_san != story.played_san and (effects or isinstance(getattr(story.best_move_story, "main", None), MoveEffect)):
            required.append(RequiredFact(
                f"Compare {story.played_san} with {story.preferred_san}",
                [[story.played_san], [story.preferred_san]]))
        for effect in effects:
            required.append(_effect_requirement(effect, story.preferred_san))
        if isinstance(main, MoveEffect) and main.line == "played" and main.weight < 0:
            required.append(_effect_requirement(main, story.played_san))
    if (story.type not in {"UNEXPLAINED", "STATIC"} and story.classification not in POSITIVE
            and story.preferred_san and story.preferred_san != story.played_san and story.best_move_story and isinstance(story.best_move_story.main, (MoveEffect, MotifEvidence))):
        required.append(RequiredFact(f"Recommend {story.preferred_san}", [[story.preferred_san]]))
    if story.classification not in POSITIVE and story.preferred_san != story.played_san and story.best_move_story:
        best = story.best_move_story.main
        if isinstance(best, MoveEffect) and best.weight > 0 and story.type != "UNEXPLAINED" and not (isinstance(main, MotifEvidence) and any(counter.name == "only move" for counter in main.countermeasures)) and best.effect_id != "escapes_check":
            required.append(_effect_requirement(best, story.preferred_san))
    for finding in [story.main, *story.support]:
        if isinstance(finding, MotifEvidence) and finding.motif_id in {"king_hunt", "exposed_king"}:
            if finding.motif_id == "exposed_king":
                king_square = finding.squares[0]
                square_or_move = [king_square, *[note.san for note in story.key_line if note.san.startswith("K") and note.uci[2:4] == king_square]]
                required.append(RequiredFact(finding.fact, [["king"], ["exposed", "shelter", "exposes"], square_or_move]))
            if finding.motif_id == "king_hunt":
                for note in story.key_line[1:7]:
                    if note.tags.get("check"):
                        required.append(RequiredFact(f"Include the check {note.san}", [[note.san]]))
            if "castling rights" in finding.fact and finding.motif_id == "exposed_king":
                required.append(RequiredFact("Castling rights lost", [["castle", "castling"]]))
    return required
