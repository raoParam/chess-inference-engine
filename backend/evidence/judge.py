"""Choose a single explanation supported by the submitted legal lines."""

from dataclasses import replace

import chess

from backend.evidence.config import (
    POSITIVE_GRADES, STATIC_MAX_EP, STATIC_MIN_GAP, STATIC_NEGATIVE_MIN_EP, TACTIC_MIN_CERTAINTY,
    TACTIC_MIN_EP, TACTIC_MIN_MATERIAL,
)
from backend.evidence.motifs.base import _ep
from backend.evidence.motifs.registry import run_all
from backend.evidence.ledger import build_ledger
from backend.evidence.static.effects import describe_move_effects
from backend.evidence.static.finder import find_static
from backend.evidence.timeline import replay
from backend.evidence.types import MotifEvidence, MoveEffect, Story, VerifiedPack
from backend.evidence.requirements import required_facts_for

GENERIC_MATES = {"mate_against", "mate_played", "missed_mate"}
LOSS_MOTIFS = {"hanging_piece", "bad_exchange", "trapped_piece"}
STATIC_POSITIVE_GRADES = POSITIVE_GRADES | {"EXCELLENT", "GOOD", "BOOK"}


def _score(verified, moves, line, mover):
    board = chess.Board(verified.pack.fen_before)
    for uci in moves:
        board.push_uci(uci)
    return float(board.turn != mover) if board.is_checkmate() else _ep(line, mover)


def _dedupe(items: list[MotifEvidence]) -> list[MotifEvidence]:
    result = []
    for item in items:
        same_line = [other for other in items if other.line == item.line and abs(other.ply_index - item.ply_index) <= 1]
        if item.motif_id == "bad_exchange" and any(
            other.motif_id == "hanging_piece" and set(other.squares) & set(item.squares) for other in same_line
        ):
            continue
        if item.motif_id == "back_rank_weakness" and any(
            other.line == item.line and other.impact.mate_in is not None and other.motif_id != "back_rank_weakness"
            for other in items
        ):
            continue
        if item.motif_id in GENERIC_MATES and any(
            other.motif_id.endswith("_mate") and other.motif_id not in GENERIC_MATES for other in same_line
        ):
            continue
        if item.motif_id.endswith("_mate") and item.motif_id not in GENERIC_MATES:
            generic = next((other for other in same_line if other.motif_id in GENERIC_MATES), None)
            if generic:
                item = replace(item, countermeasures=generic.countermeasures)
        if any(other.motif_id == item.motif_id and other.squares == item.squares for other in result):
            continue
        result.append(item)
    return result


def _select(verified, motifs, findings, effects, grade, loss, impact, positive, *, best=False):
    mover = chess.Board(verified.pack.fen_before).turn
    line_name = "best" if best else "played"
    eligible = []
    for item in motifs:
        beneficiary = item.side
        if item.motif_id in LOSS_MOTIFS:
            beneficiary = "opponent" if item.side == "mover" else "mover"
        if positive:
            relevant = item.line == line_name and beneficiary == "mover"
        else:
            relevant = (item.line == "played" and beneficiary == "opponent") or (
                item.line == "best" and beneficiary == "mover"
            )
        if relevant and item.certainty >= TACTIC_MIN_CERTAINTY and (
            abs(item.impact.material_swing) >= TACTIC_MIN_MATERIAL or item.impact.mate_in is not None
            or (impact >= TACTIC_MIN_EP and not positive and abs(item.impact.ep_swing or 0) >= TACTIC_MIN_EP)
            or (impact >= TACTIC_MIN_EP and positive)
        ):
            eligible.append(replace(item, impact=replace(item.impact, ep_swing=round(impact, 4) if positive else item.impact.ep_swing)))
    eligible = _dedupe(eligible)
    eligible.sort(key=lambda item: (
        -(10 if item.impact.mate_in is not None else 0) - max(abs(item.impact.material_swing) / 9, abs(impact)),
        item.motif_id in GENERIC_MATES, item.motif_id == "generic_mate",
    ))
    main = None
    support = []
    kind = "NONE"
    confidence = verified.confidence
    if eligible:
        main = eligible[0]
        support = eligible[1:3]
        confidence = min(confidence, main.certainty)
        kind = "TACTICAL"
        line_name = main.line
    else:
        played_effects = effects("best" if best else "played")
        if grade in STATIC_POSITIVE_GRADES:
            selected = [effect for effect in played_effects if effect.weight > 0][:2]
        else:
            recommendation = effects("best") if verified.best_line and verified.best_line[0] != verified.pack.move_uci else []
            selected = [effect for effect in played_effects if effect.weight < 0 and loss >= STATIC_NEGATIVE_MIN_EP][:1]
            selected += [effect for effect in recommendation if effect.weight > 0][:1 if selected else 2]
        if selected:
            main, *support = selected
            kind = "STATIC"
            line_name = main.line
    if kind == "NONE" and impact < STATIC_MAX_EP:
        directional = [finding for finding in findings if finding.gap >= STATIC_MIN_GAP and
                       ((finding.value_played > finding.value_best) == (finding.side == "mover")) == positive]
        if directional:
            main = directional[0]
            support = directional[1:3]
            kind = "STATIC"
    elif kind == "NONE" and not positive:
        kind = "UNEXPLAINED"
    moves = verified.best_line if line_name == "best" else verified.played_line
    if kind in ("NONE", "UNEXPLAINED") or isinstance(main, MoveEffect):
        moves = moves[:1]
    timeline = replay(verified.pack.fen_before, moves)
    actual = replay(verified.pack.fen_before, [verified.pack.move_uci]).plies[0]
    squares = sorted({uci[i:i+2] for uci in [*moves, actual.uci] for i in (0, 2)})
    pieces = sorted({piece for ply in [*timeline.plies, actual] for piece in (ply.piece, ply.captured) if piece})
    preferred = replay(verified.pack.fen_before, verified.best_line[:1]).plies
    preferred_san = preferred[0].san if preferred else ""
    allowed = {ply.uci: ply.san for ply in [*timeline.plies, actual, *preferred]}
    squares = sorted(set(squares) | {uci[i:i+2] for uci in allowed for i in (0, 2)})
    story = Story(kind, main, support, [ply.san for ply in timeline.plies], confidence,
                 "white" if mover else "black", grade, round(loss, 4), list(verified.warnings),
                 verified.pack.fen_before, moves[0] if best and moves else verified.pack.move_uci, squares, pieces)
    story.played_san = timeline.plies[0].san if best and timeline.plies else actual.san
    story.preferred_san = preferred_san
    story.allowed_moves = allowed
    story.required_facts = required_facts_for(story)
    return story


def build_story(verified_pack: VerifiedPack, classification: str | None = None) -> Story:
    """Route a move to a verified tactic, positional finding, or honest fallback."""
    verified = verified_pack
    pack = verified.pack
    mover = chess.Board(pack.fen_before).turn
    before = _score(verified, verified.best_line, pack.before_lines[0] if pack.before_lines else None, mover)
    after = _score(verified, verified.played_line, pack.after_lines[0] if pack.after_lines else None, mover)
    loss = max(0.0, before - after) if before is not None and after is not None else 0.0
    motifs = run_all(verified)
    if classification is None:
        if verified.best_line and pack.move_uci == verified.best_line[0]:
            classification = "BEST"
        elif loss >= TACTIC_MIN_EP and any(item.motif_id in ("missed_capture", "missed_mate") for item in motifs):
            classification = "MISS"
        else:
            classification = next(grade for threshold, grade in (
                (.02, "EXCELLENT"), (.05, "GOOD"), (.10, "INACCURACY"), (.20, "MISTAKE"), (1, "BLUNDER")
            ) if loss <= threshold)
    positive = classification in STATIC_POSITIVE_GRADES
    alternatives = [line for line in pack.before_lines[1:] if line.pv and line.pv[0] != pack.move_uci]
    second = alternatives[0] if alternatives else None
    second_score = _score(verified, second.pv, second, mover) if second else None
    gap = max(0, after - second_score) if after is not None and second_score is not None else 0.0
    comparison = replace(verified, best_line=second.pv) if positive and second else verified
    findings = find_static(comparison)
    root = chess.Board(pack.fen_before)
    ledger_before = None
    effect_cache = {}

    def effects(line_name):
        nonlocal ledger_before
        moves = verified.best_line if line_name == "best" else verified.played_line
        if not moves:
            return []
        uci = moves[0]
        if uci not in effect_cache:
            if ledger_before is None:
                ledger_before = build_ledger(root)
            after_board = root.copy(stack=False)
            after_board.push_uci(uci)
            effect_cache[uci] = describe_move_effects(ledger_before, build_ledger(after_board), uci)
        return [replace(effect, line=line_name) for effect in effect_cache[uci]]

    story = _select(verified, motifs, findings, effects, classification, loss, gap if positive else loss, positive)
    if verified.best_line:
        best_alt = next((line for line in pack.before_lines[1:] if line.pv and line.pv[0] != verified.best_line[0]), None)
        alt_score = _score(verified, best_alt.pv, best_alt, mover) if best_alt else None
        best_gap = max(0, before - alt_score) if before is not None and alt_score is not None else 0.0
        best_comparison = replace(verified, played_line=verified.best_line, best_line=best_alt.pv) if best_alt else replace(verified, played_line=verified.best_line)
        story.best_move_story = _select(verified, motifs, find_static(best_comparison), effects, "BEST", 0, best_gap, True, best=True)
    return story
