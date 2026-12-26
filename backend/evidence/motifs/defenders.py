"""Defender removal and forced material concessions in a demonstrated line."""

import chess

from backend.evidence.motifs.base import DefenceCheck, LineContext, capture_gain, material_defence, name, responses
from backend.evidence.motifs.registry import motif
from backend.evidence.timeline import see
from backend.evidence.types import MotifEvidence


def _defence_counters(board: chess.Board, offered: chess.Square, target: chess.Square, check: DefenceCheck):
    return [
        responses(board, "take the offered piece", lambda move: move.to_square == offered and board.is_capture(move), check),
        responses(board, "move the target", lambda move: move.from_square == target, check),
        responses(board, "counter-check", board.gives_check, check),
    ]


@motif("removal_of_defender")
def removal_of_defender(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 2):
        before, after, reply = ctx.boards[index:index + 3]
        actor = before.turn
        first = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        second = chess.Move.from_uci(ctx.timeline.plies[index + 2].uci)
        defender = before.piece_at(first.to_square)
        target = before.piece_at(second.to_square)
        if not before.is_capture(first) or not defender or not target or defender.color == actor or target.color == actor:
            if trace is not None:
                ctx.reject(trace, 'removal_of_defender', 'not before.is_capture(first) or not defender or (not target) or (defender.color == actor) or (target.color == actor)', ply_index=index)
            continue
        if first.to_square == second.to_square or second.to_square not in before.attacks(first.to_square):
            if trace is not None:
                ctx.reject(trace, 'removal_of_defender', 'first.to_square == second.to_square or second.to_square not in before.attacks(first.to_square)', ply_index=index)
            continue
        if reply.piece_at(second.to_square) != target or (capture_gain(reply, second) or 0) <= 0:
            if trace is not None:
                ctx.reject(trace, 'removal_of_defender', 'reply.piece_at(second.to_square) != target or (capture_gain(reply, second) or 0) <= 0', ply_index=index)
            continue
        if see(before, second.to_square, actor) > 0 or ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'removal_of_defender', 'see(before, second.to_square, actor) > 0 or ctx.swing_for(actor) <= 0', ply_index=index)
            continue
        if after.attackers(not actor, second.to_square):
            if trace is not None:
                ctx.reject(trace, 'removal_of_defender', 'after.attackers(not actor, second.to_square)', ply_index=index)
            continue
        defender_name = chess.piece_name(defender.piece_type)
        target_name = chess.piece_name(target.piece_type)
        return ctx.evidence(
            "removal_of_defender", actor, index, [first.to_square, second.to_square],
            [defender_name, target_name],
            {"removed_defender": name(first.to_square), "target": name(second.to_square)},
            [f"The {defender_name} defended the {target_name} before being captured.",
             "With that defender gone, nothing guards the target.",
             f"{reply.san(second)} profits from the newly exposed target."],
            _defence_counters(after, first.to_square, second.to_square,
                              material_defence(after, [first.to_square, second.to_square], baseline=before)),
            f"Capturing the {defender_name} removes the protection of the {target_name} on {name(second.to_square)}.",
        )
    return None


def _diverted(ctx: LineContext, kind: str, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 2):
        before, after, reply = ctx.boards[index:index + 3]
        actor = before.turn
        first, forced_reply, second = (chess.Move.from_uci(ctx.timeline.plies[i].uci) for i in range(index, index + 3))
        if before.is_capture(first) != (kind == "overloading"):
            if trace is not None:
                ctx.reject(trace, kind, "before.is_capture(first) != (kind == 'overloading')", ply_index=index)
            continue
        if forced_reply.to_square != first.to_square or not after.is_capture(forced_reply):
            if trace is not None:
                ctx.reject(trace, kind, 'forced_reply.to_square != first.to_square or not after.is_capture(forced_reply)', ply_index=index)
            continue
        defender = forced_reply.from_square
        target = second.to_square
        if defender == target or first.to_square == target or not before.piece_at(defender) or not before.piece_at(target):
            if trace is not None:
                ctx.reject(trace, kind, 'defender == target or first.to_square == target or not before.piece_at(defender) or (not before.piece_at(target))', ply_index=index)
            continue
        if before.piece_at(target).color == actor or target not in before.attacks(defender):
            if trace is not None:
                ctx.reject(trace, kind, 'before.piece_at(target).color == actor or target not in before.attacks(defender)', ply_index=index)
            continue
        if kind == "overloading" and first.to_square not in before.attacks(defender):
            if trace is not None:
                ctx.reject(trace, kind, "kind == 'overloading' and first.to_square not in before.attacks(defender)", ply_index=index)
            continue
        if see(before, target, actor) > 0 or reply.attackers(not actor, target):
            if trace is not None:
                ctx.reject(trace, kind, 'see(before, target, actor) > 0 or reply.attackers(not actor, target)', ply_index=index)
            continue
        if reply.piece_at(target) != before.piece_at(target) or (capture_gain(reply, second) or 0) <= 0 or ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, kind, 'reply.piece_at(target) != before.piece_at(target) or (capture_gain(reply, second) or 0) <= 0 or ctx.swing_for(actor) <= 0', ply_index=index)
            continue
        defender_name = chess.piece_name(before.piece_type_at(defender))
        victim_name = chess.piece_name(before.piece_type_at(target))
        reason = "The same defender guarded both targets." if kind == "overloading" else "The defender takes the offered piece."
        return ctx.evidence(
            kind, actor, index, [defender, first.to_square, target],
            [defender_name, victim_name],
            {"defender": name(defender), "decoy_square": name(first.to_square), "target": name(target)},
            [reason, f"{after.san(forced_reply)} moves the defender off its original square.",
             f"That leaves the second target undefended and {reply.san(second)} wins material."],
            _defence_counters(after, first.to_square, target,
                              material_defence(after, [first.to_square, target], baseline=before)),
            f"The {defender_name} leaves its defence of the {victim_name} on {name(target)} and the target falls.",
        )
    return None


@motif("overloading")
def overloading(ctx: LineContext, trace=None) -> MotifEvidence | None:
    return _diverted(ctx, "overloading", trace)


@motif("deflection_decoy")
def deflection_decoy(ctx: LineContext, trace=None) -> MotifEvidence | None:
    return _diverted(ctx, "deflection_decoy", trace)


@motif("attraction")
def attraction(ctx: LineContext, trace=None) -> MotifEvidence | None:
    """Narrow forced king-attraction-to-mate detector.

    Matches a 3-ply sequence (first, forced_reply, second) where:
    1. `first` offers a piece on `attraction_square`.
    2. `forced_reply` is the ONLY legal reply, and it is a capture by the enemy king
       onto `attraction_square` (from a different square).
    3. `second` delivers checkmate with the mated king still on `attraction_square`.
    """
    for index in range(len(ctx.timeline.plies) - 2):
        before, after, reply = ctx.boards[index:index + 3]
        actor = before.turn
        first, forced_reply, second = (chess.Move.from_uci(ctx.timeline.plies[i].uci) for i in range(index, index + 3))
        sq = first.to_square
        if not after.is_capture(forced_reply) or forced_reply.to_square != sq:
            if trace is not None:
                ctx.reject(trace, "attraction", "reply is not a capture on the offered square", ply_index=index)
            continue
        moving = after.piece_at(forced_reply.from_square)
        if moving is None or moving.color == actor or moving.piece_type != chess.KING or forced_reply.from_square == sq:
            if trace is not None:
                ctx.reject(trace, "attraction", "reply is not a king capture onto the offered square", ply_index=index)
            continue
        if not ctx.timeline.plies[index + 1].forced:
            if trace is not None:
                ctx.reject(trace, "attraction", "king capture was not forced", ply_index=index)
            continue
        final = ctx.boards[index + 3]
        if not final.is_checkmate() or final.king(not actor) != sq:
            if trace is not None:
                ctx.reject(trace, "attraction", "follow-up does not checkmate the king on the attraction square", ply_index=index)
            continue
        checkers = list(final.checkers())
        if not checkers:
            continue
        offered_name = chess.piece_name(after.piece_type_at(sq))
        mating_name = chess.piece_name(final.piece_type_at(checkers[0]))
        return ctx.evidence(
            "attraction", actor, index, [sq, checkers[0]],
            [offered_name, "king", mating_name],
            {
                "attraction_square": name(sq),
                "king": name(sq),
                "mating_piece": name(checkers[0]),
                "offered_piece": offered_name,
            },
            [
                f"{before.san(first)} forces the king onto {name(sq)}.",
                f"{after.san(forced_reply)} is the only legal reply.",
                f"{reply.san(second)} delivers checkmate on {name(sq)}.",
            ],
            [responses(after, "king capture", lambda m: m.to_square == sq and after.is_capture(m), material_defence(after, [sq], baseline=before))],
            f"{before.san(first)} lures the king onto {name(sq)}, leading to checkmate with {reply.san(second)}.",
        )
    return None
