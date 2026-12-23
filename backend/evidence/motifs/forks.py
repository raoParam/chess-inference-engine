"""Material-winning forks verified by the line and static exchanges."""

import chess

from backend.evidence.motifs.base import (
    LineContext, as_turn, capture_gain, combine_defences, material_defence, material_phrase,
    mate_defence, name, responses,
)
from backend.evidence.motifs.registry import motif
from backend.evidence.timeline import see
from backend.evidence.types import MotifEvidence


def _targets(board: chess.Board, square: chess.Square, actor: chess.Color) -> list[chess.Square]:
    potential = as_turn(board, actor)
    targets = []
    for target in board.attacks(square):
        victim = board.piece_at(target)
        if not victim or victim.color == actor or victim.piece_type == chess.PAWN:
            continue
        if victim.piece_type == chess.KING:
            targets.append(target)
            continue
        move = chess.Move(square, target)
        if (capture_gain(potential, move) or 0) > 0:
            targets.append(target)
    return targets


@motif("fork")
def fork(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index, ply in enumerate(ctx.timeline.plies[:ctx.timeline.quiet_end_index]):
        before, after = ctx.boards[index:index + 2]
        actor = before.turn
        move = chess.Move.from_uci(ply.uci)
        square = move.to_square
        if see(after, square, not actor) > 0:
            if trace is not None:
                ctx.reject(trace, "fork", "forker capturable with gain", ply_index=index)
            continue
        if ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, "fork", "line wins no material", ply_index=index)
            continue
        targets = _targets(after, square, actor)
        if len(targets) < 2:
            if trace is not None:
                ctx.reject(trace, 'fork', 'fewer than two profitable fork targets', ply_index=index)
            continue
        # Require the forking piece itself to capture one of its original fork targets.
        capture_index = next((
            later for later in range(index + 2, ctx.timeline.quiet_end_index, 2)
            if chess.Move.from_uci(ctx.timeline.plies[later].uci).from_square == square
        ), None)
        if capture_index is None:
            if trace is not None:
                ctx.reject(trace, 'fork', 'the forker never captures a target in this line', ply_index=index)
            continue
        capture = chess.Move.from_uci(ctx.timeline.plies[capture_index].uci)
        following = ctx.boards[capture_index]
        if capture.to_square not in targets or not following.is_capture(capture):
            if trace is not None:
                ctx.reject(trace, 'fork', 'the subsequent move does not capture a fork target', ply_index=index)
            continue
        if following.piece_at(square) != after.piece_at(square) or (capture_gain(following, capture) or 0) <= 0:
            if trace is not None:
                ctx.reject(trace, 'fork', 'the original forker is gone or its capture has no material gain', ply_index=index)
            continue
        target_pieces = [chess.piece_name(after.piece_type_at(target)) for target in targets]
        kind = "family" if len(targets) >= 3 and "king" in target_pieces and "queen" in target_pieces else (
            "royal" if "king" in target_pieces and "queen" in target_pieces else "fork"
        )

        def defend_other(candidate: chess.Move) -> bool:
            position = after.copy(stack=False)
            position.push(candidate)
            return any(
                target != candidate.from_square and position.piece_at(target) == after.piece_at(target)
                and len(position.attackers(not actor, target)) > len(after.attackers(not actor, target))
                for target in targets
            )

        description = " and ".join(f"the {piece} on {name(target)}" for piece, target in zip(target_pieces, targets))
        check = material_defence(after, targets)
        if after.is_check():
            check = combine_defences(check, mate_defence)
        won = material_phrase(ctx.swing_for(actor), [ctx.timeline.plies[capture_index].captured or "pawn"])
        king_must_move = after.is_check() and all(candidate.from_square == after.king(after.turn) for candidate in after.legal_moves)
        return ctx.evidence(
            "fork", actor, index, [square, *targets], [ply.piece, *target_pieces],
            {"forker": name(square), "targets": [name(target) for target in targets], "kind": kind,
             "king_must_move": king_must_move},
            [f"The {ply.piece} on {name(square)} attacks {description} at once.",
             "Taking the attacking piece cannot win material.",
             f"{following.san(capture)} wins {won}."],
            [responses(after, "counter-check", after.gives_check, check),
             responses(after, "move a target", lambda candidate: candidate.from_square in targets, check),
             responses(after, "defend the other target", defend_other, check),
             responses(after, "capture the forker", lambda candidate: candidate.to_square == square and after.is_capture(candidate), check)],
            f"The {ply.piece} on {name(square)} forks {description}, then {following.san(capture)} wins {won}.",
        )
    return None
