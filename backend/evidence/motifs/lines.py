"""Verified line-opening tactics and profitable skewer-shaped exchanges."""

import chess

from backend.evidence.motifs.base import (
    DefenceCheck, LineContext, capture_gain, combine_defences, material_defence, mate_defence, name, responses,
)
from backend.evidence.motifs.registry import motif
from backend.evidence.types import MotifEvidence


def _ray_counters(board: chess.Board, slider: chess.Square, target: chess.Square, check: DefenceCheck):
    between = chess.between(slider, target)
    return [
        responses(board, "capture the slider", lambda move: move.to_square == slider and board.is_capture(move), check),
        responses(board, "move the target", lambda move: move.from_square == target, check),
        responses(board, "interpose", lambda move: bool(chess.BB_SQUARES[move.to_square] & between), check),
        responses(board, "counter-check", board.gives_check, check),
    ]


@motif("skewer")
def skewer(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 2):
        before, after, reply = ctx.boards[index:index + 3]
        actor = before.turn
        if ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'skewer', 'ctx.swing_for(actor) <= 0', ply_index=index)
            continue
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        defender_move = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        capture = chess.Move.from_uci(ctx.timeline.plies[index + 2].uci)
        for ray in ctx.rays(index + 1, actor)[1]:
            slider, front, behind = map(chess.parse_square, (ray.slider, ray.front, ray.behind))
            if slider != move.to_square or defender_move.from_square != front:
                if trace is not None:
                    ctx.reject(trace, 'skewer', 'slider != move.to_square or defender_move.from_square != front', ply_index=index)
                continue
            if capture != chess.Move(slider, behind) or (capture_gain(reply, capture) or 0) <= 0:
                if trace is not None:
                    ctx.reject(trace, 'skewer', 'capture != chess.Move(slider, behind) or (capture_gain(reply, capture) or 0) <= 0', ply_index=index)
                continue
            front_name = chess.piece_name(after.piece_type_at(front))
            behind_name = chess.piece_name(after.piece_type_at(behind))
            check = material_defence(after, [front, behind])
            if after.is_check():
                check = combine_defences(check, mate_defence)
            return ctx.evidence(
                "skewer", actor, index, [slider, front, behind],
                [ctx.timeline.plies[index].piece, front_name, behind_name],
                {"slider": ray.slider, "front": ray.front, "behind": ray.behind},
                [f"The more valuable {front_name} stands in front of the {behind_name}.",
                 f"{after.san(defender_move)} clears the line.",
                 f"{reply.san(capture)} wins the rear target in a material-winning exchange."],
                _ray_counters(after, slider, front, check),
                f"The attack on the {front_name} on {name(front)} exposes the {behind_name} on {name(behind)}.",
            )
    return None


def _revealed(before: chess.Board, after: chess.Board, move: chess.Move, actor: chess.Color):
    """Stationary friendly sliders newly attacking an enemy occupied square via the vacated origin."""
    for slider in chess.scan_forward(after.occupied_co[actor]):
        piece = after.piece_at(slider)
        if slider == move.to_square or piece.piece_type not in (chess.ROOK, chess.BISHOP, chess.QUEEN):
            continue
        if before.piece_at(slider) != piece:
            continue
        for target in after.attacks(slider) - before.attacks(slider):
            if not after.piece_at(target) or after.piece_at(target).color == actor:
                continue
            if chess.BB_SQUARES[move.from_square] & chess.between(slider, target):
                yield slider, target


@motif("discovered_attack")
def discovered_attack(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 2):
        before, after, reply = ctx.boards[index:index + 3]
        actor = before.turn
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        capture = chess.Move.from_uci(ctx.timeline.plies[index + 2].uci)
        if ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'discovered_attack', 'ctx.swing_for(actor) <= 0', ply_index=index)
            continue
        for slider, target in _revealed(before, after, move, actor):
            if after.piece_type_at(target) == chess.KING:
                if trace is not None:
                    ctx.reject(trace, 'discovered_attack', 'after.piece_type_at(target) == chess.KING', ply_index=index)
                continue
            if capture != chess.Move(slider, target) or (capture_gain(reply, capture) or 0) <= 0:
                if trace is not None:
                    ctx.reject(trace, 'discovered_attack', 'capture != chess.Move(slider, target) or (capture_gain(reply, capture) or 0) <= 0', ply_index=index)
                continue
            slider_name = chess.piece_name(after.piece_type_at(slider))
            target_name = chess.piece_name(after.piece_type_at(target))
            trigger_san = before.san(move)
            lead = f"Later, {trigger_san}" if index > 0 else trigger_san
            return ctx.evidence(
                "discovered_attack", actor, index, [move.from_square, slider, target],
                [ctx.timeline.plies[index].piece, slider_name, target_name],
                {"slider": name(slider), "target": name(target), "vacated": name(move.from_square),
                 "trigger_san": trigger_san, "delayed": index > 0},
                ["Moving the piece opens the attack.",
                 "The target was shielded before the move.",
                 f"{reply.san(capture)} wins the exposed piece."],
                _ray_counters(after, slider, target, material_defence(after, [target])),
                f"{lead} uncovers the {slider_name}'s attack on the {target_name} on {name(target)}, which is then captured.",
            )
    return None


@motif("discovered_check")
def discovered_check(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index, ply in enumerate(ctx.timeline.plies):
        if not ply.is_check:
            if trace is not None:
                ctx.reject(trace, 'discovered_check', 'not ply.is_check', ply_index=index)
            continue
        before, after = ctx.boards[index:index + 2]
        move = chess.Move.from_uci(ply.uci)
        king = after.king(after.turn)
        for slider, target in _revealed(before, after, move, before.turn):
            if target != king or slider not in after.checkers():
                if trace is not None:
                    ctx.reject(trace, 'discovered_check', 'target != king or slider not in after.checkers()', ply_index=index)
                continue
            piece = chess.piece_name(after.piece_type_at(slider))
            trigger_san = ply.san
            lead = f"Later, {trigger_san}" if index > 0 else trigger_san
            return ctx.evidence(
                "discovered_check", before.turn, index, [move.from_square, slider, king],
                [ply.piece, piece, "king"],
                {"checker": name(slider), "king": name(king), "vacated": name(move.from_square),
                 "trigger_san": trigger_san, "delayed": index > 0},
                ["The stationary slider was blocked by the moved piece.",
                 "Once the piece moves, the hidden attack becomes check."],
                _ray_counters(after, slider, king, mate_defence),
                f"{lead} uncovers check from the {piece} on {name(slider)}.",
            )
    return None


@motif("double_check")
def double_check(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index, ply in enumerate(ctx.timeline.plies):
        after = ctx.boards[index + 1]
        checkers = list(after.checkers())
        if len(checkers) != 2:
            if trace is not None:
                ctx.reject(trace, 'double_check', 'len(checkers) != 2', ply_index=index)
            continue
        king = after.king(after.turn)
        if any(move.from_square != king for move in after.legal_moves):
            if trace is not None:
                ctx.reject(trace, 'double_check', 'any((move.from_square != king for move in after.legal_moves))', ply_index=index)
            continue
        return ctx.evidence(
            "double_check", not after.turn, index, [king, *checkers],
            ["king", *[chess.piece_name(after.piece_type_at(sq)) for sq in checkers]],
            {"king": name(king), "checkers": [name(sq) for sq in checkers]},
            ["Two distinct pieces simultaneously check the king.",
             "All legal replies move the king."],
            [responses(after, "king flight", lambda move: move.from_square == king, mate_defence),
             responses(after, "capture or block with another piece", lambda move: move.from_square != king, mate_defence)],
            f"{ply.san} gives check with two pieces at once.",
        )
    return None


@motif("x_ray")
def x_ray(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 1):
        before, after = ctx.boards[index:index + 2]
        actor = after.turn
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        capture = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        if ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'x_ray', 'ctx.swing_for(actor) <= 0', ply_index=index)
            continue
        for ray in ctx.rays(index, actor)[2]:
            slider, front, behind = map(chess.parse_square, (ray.slider, ray.front, ray.behind))
            if move.from_square != front or before.piece_at(front).color == actor:
                if trace is not None:
                    ctx.reject(trace, 'x_ray', 'move.from_square != front or before.piece_at(front).color == actor', ply_index=index)
                continue
            if before.piece_at(behind).color == actor or behind in before.attacks(slider):
                if trace is not None:
                    ctx.reject(trace, 'x_ray', 'before.piece_at(behind).color == actor or behind in before.attacks(slider)', ply_index=index)
                continue
            if capture != chess.Move(slider, behind) or (capture_gain(after, capture) or 0) <= 0:
                if trace is not None:
                    ctx.reject(trace, 'x_ray', 'capture != chess.Move(slider, behind) or (capture_gain(after, capture) or 0) <= 0', ply_index=index)
                continue
            slider_name = chess.piece_name(before.piece_type_at(slider))
            target_name = chess.piece_name(before.piece_type_at(behind))
            return ctx.evidence(
                "x_ray", actor, index, [slider, front, behind], [slider_name, target_name],
                {"slider": ray.slider, "blocker": ray.front, "behind": ray.behind},
                ["One piece stood between the attacker and its target.",
                 "Once that piece moves, the attack is open.",
                 f"{after.san(capture)} wins the exposed piece."],
                _ray_counters(before, slider, behind, material_defence(before, [front, behind])),
                f"The {slider_name} on {name(slider)} wins the {target_name} on {name(behind)} after the intervening piece moves.",
            )
    return None
