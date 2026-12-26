"""Choose a single explanation supported by the submitted legal lines."""

from dataclasses import replace
from collections import Counter

import chess

from backend.evidence.annotate import annotate_line
from backend.engine.opening_book import lookup_opening_sequence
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
from backend.evidence.causal import build_coaching_plan, compare_branches
from backend.evidence.claims import motif_to_claim
from backend.evidence.types import (
    CausalComparison, ChessClaim, CoachingPlan, MotifEvidence, MoveEffect, Story, VerifiedPack,
)
from backend.evidence.requirements import required_facts_for
from backend.inference.classifier import verified_classification

GENERIC_MATES = {"mate_against", "mate_played", "missed_mate"}
LOSS_MOTIFS = {"hanging_piece", "bad_exchange"}
ATTACK_MOTIFS = {"forcing_attack", "sacrificial_fork", "exposed_king", "king_hunt"}
STATIC_POSITIVE_GRADES = POSITIVE_GRADES | {"EXCELLENT", "GOOD", "BOOK"}


def _weak_square(finding: MotifEvidence, ledger) -> MotifEvidence:
    """Describe a numerical imbalance on the key square before the played move."""
    board = chess.Board(ledger.fen)
    if finding.line != "played":
        return finding
    if finding.motif_id == "hanging_piece":
        square = finding.roles.get("hanging")
        defending = board.turn if finding.side == "mover" else not board.turn
    elif finding.impact.mate_in is not None and finding.side == "opponent":
        checkers = finding.roles.get("checkers", [])
        square = checkers[0] if len(checkers) == 1 else None
        defending = board.turn
    else:
        return finding
    if not square:
        return finding
    own = ledger.white if defending else ledger.black
    enemy = ledger.black if defending else ledger.white
    if square in own.pieces:
        attackers, defenders = own.pieces[square].attackers, own.pieces[square].defenders
    elif square in enemy.pieces:
        attackers, defenders = enemy.pieces[square].defenders, enemy.pieces[square].attackers
    else:
        target = chess.parse_square(square)
        attackers = [chess.square_name(sq) for sq in board.attackers(not defending, target)]
        defenders = [chess.square_name(sq) for sq in board.attackers(defending, target)]
    if len(attackers) <= len(defenders) or not attackers:
        return finding
    attack_names = [enemy.pieces[sq].piece for sq in attackers]
    defence_names = [own.pieces[sq].piece for sq in defenders]

    def describe(names):
        labels = [piece + ("s" if count > 1 else "") for piece, count in Counter(names).items()]
        return "the " + (", ".join(labels[:-1]) + " and " + labels[-1] if len(labels) > 1 else labels[0])

    fact = f"{square} was attacked by {describe(attack_names)}"
    fact += f" and defended only by {describe(defence_names)}." if defence_names else " and had no defender."
    return replace(finding, squares=sorted(set(finding.squares + [square, *attackers, *defenders])),
                   pieces=list(dict.fromkeys(finding.pieces + attack_names + defence_names)),
                   roles={**finding.roles, "weak_square_cause": fact,
                          "weak_square": {"square": square, "attackers": attack_names, "defenders": defence_names}},
                   works_because=[*finding.works_because, fact])


def _score(verified, moves, line, mover):
    board = chess.Board(verified.pack.fen_before)
    for uci in moves:
        board.push_uci(uci)
    return float(board.turn != mover) if board.is_checkmate() else _ep(line, mover, verified.pack.player_rating)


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


def _select(verified, motifs, findings, effects, grade, loss, impact, positive, *, best=False, trace=None):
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
        attack = item.motif_id in ATTACK_MOTIFS
        swing = item.impact.ep_swing
        threshold = STATIC_NEGATIVE_MIN_EP
        if not positive and swing is not None:
            relevant = relevant and (swing <= -threshold if item.line == "played" else swing >= threshold)
        certain = item.certainty >= (.8 if attack else TACTIC_MIN_CERTAINTY)
        significant = (
            abs(item.impact.material_swing) >= TACTIC_MIN_MATERIAL or item.impact.mate_in is not None
            or (impact >= threshold and not positive and abs(item.impact.ep_swing or 0) >= threshold)
            or (impact >= TACTIC_MIN_EP and positive)
        )
        if relevant and certain and significant:
            eligible.append(replace(item, impact=replace(item.impact, ep_swing=round(impact, 4) if positive else item.impact.ep_swing)))
        elif trace is not None:
            reason = "wrong beneficiary, line or EP direction" if not relevant else "certainty below threshold" if not certain else "impact below threshold"
            trace["router"].append(f"{grade} {line_name} story: {item.motif_id} on {item.line}: rejected for {reason} (side={item.side}, beneficiary={beneficiary}, ep_swing={swing}, threshold={threshold}).")
    if trace is not None:
        trace["router"].append(f"{grade}: expected points loss {loss:.4f}; {len(eligible)} tactics meet relevance, certainty and impact thresholds.")
    eligible = _dedupe(eligible)
    has_immediate_played_piece_loss = any(
        other.line == "played"
        and other.motif_id in LOSS_MOTIFS
        and other.ply_index == 0
        and abs(other.impact.material_swing) >= 3
        for other in eligible
    )
    # Snapshot before sort: Python clears the list during list.sort(key=...).
    double_check_keys = {
        (other.line, other.ply_index)
        for other in eligible
        if other.motif_id == "double_check"
    }
    max_played_loss_mag = max(
        (
            abs(other.impact.material_swing)
            for other in eligible
            if other.line == "played" and other.motif_id in LOSS_MOTIFS
        ),
        default=0,
    )
    eligible.sort(key=lambda item: (
        item.impact.mate_in is None,
        # A hypothetical promotion on the best branch must not hide an immediate
        # piece loss (e.g. hanging queen) on the played line.
        item.motif_id == "promotion_threat" and item.line == "best" and has_immediate_played_piece_loss,
        item.motif_id != "promotion_threat",
        # A direct material loss on the played line (e.g. hanging queen/rook/piece)
        # must outrank a smaller missed capture opportunity on the best line.
        item.motif_id == "missed_capture" and max_played_loss_mag > abs(item.impact.material_swing),
        item.motif_id not in {"forcing_attack", "sacrificial_fork"},
        item.motif_id not in ATTACK_MOTIFS,
        -abs(item.impact.material_swing),
        item.motif_id in ("overloading", "deflection_decoy"),
        item.ply_index,
        item.line != "played",
        # A double check forces the king to move and is strictly more specific
        # than the underlying discovered check on the same line and ply.
        item.motif_id == "discovered_check" and (item.line, item.ply_index) in double_check_keys,
        item.motif_id in GENERIC_MATES, item.motif_id == "generic_mate",
    ))
    main = None
    support = []
    kind = "NONE"
    confidence = verified.confidence
    played_effects = effects("best" if best else "played")
    drawbacks = [effect for effect in played_effects if effect.weight < 0 and loss >= STATIC_NEGATIVE_MIN_EP]
    # A verified newly opened checking ray is a concrete cause of the attack.
    open_line = next((effect for effect in drawbacks if effect.effect_id == "opens_line_to_own_king"), None)
    if open_line and any(item.motif_id == "king_hunt" for item in eligible):
        main = open_line
        support = [item for item in eligible if item.motif_id == "king_hunt"][:1]
        kind = "STATIC"
    elif eligible:
        main = eligible[0]
        support = eligible[1:3]
        if main.motif_id in ATTACK_MOTIFS:
            exposed = next((item for item in eligible if item.motif_id == "exposed_king" and item != main), None)
            if exposed:
                support = [exposed, *[item for item in support if item != exposed]][:2]
        confidence = min(confidence, main.certainty)
        kind = "TACTICAL"
        line_name = main.line
    elif drawbacks:
        main, *support = drawbacks[:2]
        kind = "STATIC"
    elif loss < STATIC_NEGATIVE_MIN_EP and positive:
        best_ids = {effect.effect_id for effect in effects("best")} if not best and verified.best_line and verified.best_line[0] != verified.pack.move_uci else set()
        selected = [effect for effect in played_effects if effect.weight > 0 and effect.effect_id not in best_ids][:2]
        if selected:
            main, *support = selected
            kind = "STATIC"
            line_name = main.line
        elif best_ids and any(effect.weight > 0 for effect in played_effects):
            kind = "UNEXPLAINED"
    if trace is not None and not eligible and loss >= STATIC_NEGATIVE_MIN_EP:
        trace["router"].append("Loss reaches 0.05 expected points; positive effects cannot explain it.")
    if kind == "NONE" and positive and loss < TACTIC_MIN_EP and impact < STATIC_MAX_EP:
        directional = [finding for finding in findings if finding.gap >= STATIC_MIN_GAP and
                       ((finding.value_played > finding.value_best) == (finding.side == "mover")) == positive]
        if directional:
            main = directional[0]
            support = directional[1:3]
            kind = "STATIC"
    if kind == "NONE" and (not positive or loss >= TACTIC_MIN_EP):
        kind = "UNEXPLAINED"
        if trace is not None:
            trace["router"].append("No verified tactic or suitable positional comparison explains the loss.")
    moves = verified.best_line if line_name == "best" else verified.played_line
    if kind == "UNEXPLAINED":
        moves = verified.played_line[:7]
    elif kind == "NONE" or (isinstance(main, MoveEffect) and not any(isinstance(item, MotifEvidence) for item in support)):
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
                 "white" if mover else "black", grade, round(loss, 4), list(dict.fromkeys([*verified.warnings, *verified.notes])),
                 verified.pack.fen_before, moves[0] if best and moves else verified.pack.move_uci, squares, pieces)
    story.material_swing = replay(verified.pack.fen_before, verified.best_line if best else verified.played_line, max_plies=len(verified.best_line if best else verified.played_line)).material_swing
    story.played_san = timeline.plies[0].san if best and timeline.plies else actual.san
    story.preferred_san = preferred_san
    story.allowed_moves = allowed
    if kind in {"TACTICAL", "UNEXPLAINED"} or any(isinstance(item, MotifEvidence) for item in support):
        story.key_line = annotate_line(verified.pack.fen_before, moves[:8])
        if kind == "TACTICAL" and isinstance(main, MotifEvidence) and main.line == "played":
            history = verified.pack.history_uci
            if history:
                historical = chess.Board()
                try:
                    for uci in history:
                        historical.push_uci(uci)
                except ValueError:
                    historical = None
                if historical is not None and historical.epd() == chess.Board(verified.pack.fen_before).epd():
                    previous = lookup_opening_sequence([*history, verified.pack.move_uci])
                    named = lookup_opening_sequence([*history, *verified.played_line])
                    if named and (not previous or named.name != previous.name):
                        story.named_line = named.name.split(", ")[-1].split(": ")[-1]
        for note in story.key_line:
            for tag in ("double_attack", "threatens", "opens_file_toward_king", "opens_diagonal_toward_king", "pin_created"):
                for detail in note.tags.get(tag, []):
                    for key, value in detail.items():
                        if key == "piece":
                            story.proof_pieces.append(value)
                        elif key in {"square", "target", "slider", "pinner", "pinned", "behind"}:
                            story.proof_squares.append(value)
        story.proof_pieces = sorted(set(story.proof_pieces))
        story.proof_squares = sorted(set(story.proof_squares))
    story.required_facts = required_facts_for(story)
    # Build coaching plan from independently validated ChessClaims, gated by
    # _select()'s beneficiary/direction eligibility and exact proof-line consistency.
    raw_claims: list[ChessClaim] = []
    for idx, item in enumerate(motifs):
        raw_claims.append(motif_to_claim(item, verified, claim_index=idx))
    compared_claims, comparison = compare_branches(verified, raw_claims)
    story.claims = compared_claims
    story.causal = comparison

    eligible_motif_keys = {
        (item.motif_id, item.line, item.ply_index) for item in eligible
    }

    from backend.evidence.annotate import narrate_line
    from backend.evidence.knowledge import finding_id, terms_for
    from backend.evidence.requirements import mate_escapes
    from backend.explanation.guard import only_immediate_mate_defence

    main_item = story.main
    key_reply_text = (
        narrate_line(story.key_line[1:3])
        if (story.classification in {"INACCURACY", "MISTAKE", "BLUNDER", "MISS"} and story.key_line and len(story.key_line) > 1)
        else ""
    )
    fallback_fact = main_item.fact if (story.type == "STATIC" and main_item is not None) else ""
    has_positional_fact = story.type == "STATIC" and main_item is not None
    if has_positional_fact and isinstance(main_item, MoveEffect):
        played_effects = [e for e in [main_item, *story.support] if isinstance(e, MoveEffect)]
        support_motifs = [m for m in story.support if isinstance(m, MotifEvidence)]
        parts = [e.fact for e in played_effects]
        if support_motifs:
            parts.extend(m.fact for m in support_motifs)
            if story.key_line:
                check_sans = [n.san for n in story.key_line[1:7] if n.tags.get("check")]
                if check_sans:
                    parts.append("Key checks: " + " ".join(check_sans) + ".")
        if parts:
            fallback_fact = " ".join(parts)

    better_move_note = ""
    if story.preferred_san and story.preferred_san != story.played_san:
        if isinstance(main_item, MotifEvidence) and only_immediate_mate_defence(main_item) == story.preferred_san:
            better_move_note = f"Better was {story.preferred_san}: the only move that avoided immediate mate."
        elif story.best_move_story and isinstance(story.best_move_story.main, MoveEffect):
            body = story.best_move_story.main.fact.split(" ", 1)[1].rstrip(".")
            better_move_note = f"Better was {story.preferred_san}: {body}."
        else:
            better_move_note = f"Better was {story.preferred_san}."

    proof_line_source = line_name if line_name in ("played", "best") else "played"
    story.coaching_plan = build_coaching_plan(
        verified,
        compared_claims,
        comparison,
        preferred_san=story.preferred_san,
        proof_line_san=story.proof_line_san,
        classification=story.classification,
        mover=story.mover,
        played_san=story.played_san,
        opening_name=story.opening_name,
        named_line=story.named_line,
        fallback_fact=fallback_fact,
        better_move_note=better_move_note,
        key_reply_text=key_reply_text,
        has_positional_fact=has_positional_fact,
        eligible_motif_keys=eligible_motif_keys,
        proof_line_source=proof_line_source,
        proof_line_uci=list(moves),
    )

    # Align headline, lesson, prior_defender_note, weak_square_note, and escape_summary
    # strictly with the SELECTED CoachingPlan.primary_claim (never stale story.main).
    selected_claim = story.coaching_plan.primary_claim
    tactic_headline = ""
    verified_lesson = ""
    escape_summary = ""
    prior_defender_note = ""
    weak_square_note = ""

    matched_motif = None
    if selected_claim is not None:
        matched_motif = next(
            (
                m for m in motifs
                if m.motif_id == selected_claim.kind
                and m.line == selected_claim.line
                and m.ply_index == selected_claim.ply_index
            ),
            None,
        )
    elif has_positional_fact and main_item is not None:
        term = next((t for t in terms_for(story) if t["id"] == finding_id(main_item)), None)
        verified_lesson = term["lesson"] if term else ""

    if matched_motif is not None:
        term = next((t for t in terms_for(story) if t["id"] == finding_id(matched_motif)), None)
        tactic_headline = term["term"] if term else ""
        verified_lesson = term["lesson"] if term else ""
        if matched_motif.motif_id in {"hanging_piece", "bad_exchange"} and matched_motif.roles.get("capture_defence_fact"):
            prior_defender_note = matched_motif.roles["capture_defence_fact"]
        if matched_motif.roles.get("weak_square_cause"):
            weak_square_note = matched_motif.roles["weak_square_cause"]
        if matched_motif.motif_id == "hanging_piece":
            owner = story.mover.title() if matched_motif.side == "mover" else ("Black" if story.mover == "white" else "White")
            if matched_motif.roles.get("ignored_threat"):
                tactic_headline = f"{owner} leaves the {matched_motif.pieces[0]} hanging"
                verified_lesson = (
                    f"Before playing a quiet or developing move, check whether your {matched_motif.pieces[0]} "
                    "or another valuable piece is already under attack."
                )
            else:
                tactic_headline = f"{owner} hangs the {matched_motif.pieces[0]}"
        elif matched_motif.motif_id == "missed_capture":
            tactic_headline = "Missed capture"
        elif matched_motif.motif_id == "fork":
            tactic_headline = "A fork wins material"
        elif matched_motif.motif_id in {"forcing_attack", "sacrificial_fork", "king_hunt"}:
            tactic_headline = {"forcing_attack": "Forcing attack", "sacrificial_fork": "Sacrificial fork", "king_hunt": "King hunt"}[matched_motif.motif_id]
            seq_sans = " ".join(n.san for n in story.key_line[1:5]) if story.key_line else ""
            exposed = next((m for m in [matched_motif, *story.support] if isinstance(m, MotifEvidence) and m.motif_id in {"exposed_king", "king_hunt"}), None)
            extra = exposed.fact if exposed else ""
            if seq_sans or extra:
                weak_square_note = " ".join(filter(None, [f"{seq_sans} chases the king." if seq_sans else "", extra]))
        if matched_motif.impact.mate_in is not None and matched_motif.roles.get("king"):
            escape_clauses = [
                f"{sq} {rel} ({pieces[0]})"
                for sq, rel, pieces in mate_escapes(matched_motif)
                if pieces
            ]
            if escape_clauses:
                escape_summary = "; ".join(escape_clauses) + "."
            else:
                escape_summary = f"The king on {matched_motif.roles['king']} has no escape."

    story.coaching_plan = replace(
        story.coaching_plan,
        tactic_headline=tactic_headline,
        verified_lesson=verified_lesson,
        escape_summary=escape_summary,
        prior_defender_note=prior_defender_note,
        weak_square_note=weak_square_note,
    )
    if trace is not None:
        trace["router"].append(f"Selected {story.type} ({getattr(story.main, 'motif_id', getattr(story.main, 'effect_id', getattr(story.main, 'feature_id', None)))}) for {line_name} line.")
    return story


def build_story(verified_pack: VerifiedPack, classification: str | None = None, trace: dict | None = None, *, opening_book_hit=False, opening_name: str | None = None) -> Story:
    """Route verified evidence; the legacy classification argument is advisory."""
    verified = verified_pack
    pack = verified.pack
    mover = chess.Board(pack.fen_before).turn
    before = _score(verified, verified.best_line, pack.before_lines[0] if pack.before_lines else None, mover)
    after = _score(verified, verified.played_line, verified.played_eval, mover)
    classification, _, loss = verified_classification(verified, opening_book_hit)
    motifs = run_all(verified, trace=trace)
    positive = classification in STATIC_POSITIVE_GRADES and loss < STATIC_NEGATIVE_MIN_EP
    alternatives = [line for line in pack.before_lines[1:] if line.pv and line.pv[0] != pack.move_uci]
    second = alternatives[0] if alternatives else None
    second_score = _score(verified, second.pv, second, mover) if second else None
    gap = max(0, after - second_score) if after is not None and second_score is not None else 0.0
    comparison = replace(verified, best_line=second.pv) if positive and second else verified
    findings = find_static(comparison)
    if trace is not None:
        from dataclasses import asdict
        trace["static_findings"] = [asdict(finding) for finding in findings]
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
            effect_cache[uci] = describe_move_effects(ledger_before, build_ledger(after_board), uci, continuation=moves[1:], trace=trace["static_effects"] if trace is not None else None)
        selected = [replace(effect, line=line_name) for effect in effect_cache[uci]
                    if not (effect.effect_id == "wins_material" and verified.compensation.get(line_name) == ("white" if mover else "black"))]
        if line_name == "best" and verified.played_line and verified.played_line[0] != uci:
            # If the played pawn vacates the king's file, a best move retaining
            # that pawn on the verified checking ray has a concrete defensive reason.
            played_move = chess.Move.from_uci(pack.move_uci)
            blocker = root.piece_at(played_move.from_square)
            best_after = root.copy(stack=False)
            best_after.push_uci(uci)
            if blocker == chess.Piece(chess.PAWN, mover) and best_after.piece_at(played_move.from_square) == blocker:
                opening = next((effect for effect in effects("played") if effect.effect_id == "opens_line_to_own_king"), None)
                king = root.king(mover)
                if opening and chess.square_file(played_move.from_square) == chess.square_file(king):
                    square = chess.square_name(played_move.from_square)
                    selected.insert(0, MoveEffect("keeps_king_cover", f"{root.san(chess.Move.from_uci(uci))} keeps the {square} pawn shielding the king.",
                                                  [square, chess.square_name(king)], ["pawn", "king"], 1.0, line="best"))
        return selected

    if trace is not None:
        effects("played")
        effects("best")
    story = _select(verified, motifs, findings, effects, classification, loss, gap if positive else loss, positive, trace=trace)
    if isinstance(story.main, MotifEvidence) and story.main.line == "played":
        if ledger_before is None:
            ledger_before = build_ledger(root)
        story.main = _weak_square(story.main, ledger_before)
    if verified.best_line:
        best_alt = next((line for line in pack.before_lines[1:] if line.pv and line.pv[0] != verified.best_line[0]), None)
        alt_score = _score(verified, best_alt.pv, best_alt, mover) if best_alt else None
        best_gap = max(0, before - alt_score) if before is not None and alt_score is not None else 0.0
        best_comparison = replace(verified, played_line=verified.best_line, best_line=best_alt.pv) if best_alt else replace(verified, played_line=verified.best_line)
        story.best_move_story = _select(verified, motifs, find_static(best_comparison), effects, "BEST", 0, best_gap, True, best=True, trace=trace)
        if not positive and story.preferred_san != story.played_san and story.type != "UNEXPLAINED":
            best_story = story.best_move_story
            for finding in [best_story.main, *best_story.support]:
                if isinstance(finding, (MotifEvidence, MoveEffect)):
                    story.proof_squares = sorted(set(story.proof_squares + finding.squares))
                    story.proof_pieces = sorted(set(story.proof_pieces + finding.pieces))
            story.proof_squares = sorted(set(story.proof_squares + best_story.proof_squares))
            story.proof_pieces = sorted(set(story.proof_pieces + best_story.proof_pieces))
            for uci, san in best_story.allowed_moves.items():
                story.allowed_moves.setdefault(uci, san)
    if opening_book_hit and story.classification != "BOOK":
        story.opening_name = opening_name
    story.required_facts = required_facts_for(story)
    # Refresh CoachingPlan once weak_square_cause, best_move_story, and opening_name are finalized.
    if story.coaching_plan is not None:
        main_item = story.main
        primary_claim = story.coaching_plan.primary_claim
        weak_square_note = story.coaching_plan.weak_square_note
        if (
            primary_claim is not None
            and isinstance(main_item, MotifEvidence)
            and main_item.motif_id == primary_claim.kind
            and main_item.line == primary_claim.line
            and main_item.ply_index == primary_claim.ply_index
            and main_item.roles.get("weak_square_cause")
        ):
            weak_square_note = main_item.roles["weak_square_cause"]
        better_move_note = story.coaching_plan.better_move_note
        if story.preferred_san and story.preferred_san != story.played_san:
            from backend.explanation.guard import only_immediate_mate_defence
            if isinstance(main_item, MotifEvidence) and only_immediate_mate_defence(main_item) == story.preferred_san:
                better_move_note = f"Better was {story.preferred_san}: the only move that avoided immediate mate."
            elif story.best_move_story and isinstance(story.best_move_story.main, MoveEffect):
                body = story.best_move_story.main.fact.split(" ", 1)[1].rstrip(".")
                better_move_note = f"Better was {story.preferred_san}: {body}."
            elif not better_move_note:
                better_move_note = f"Better was {story.preferred_san}."
        story.coaching_plan = replace(
            story.coaching_plan,
            weak_square_note=weak_square_note,
            better_move_note=better_move_note,
            opening_name=story.opening_name,
            named_line=story.named_line,
        )
    return story
