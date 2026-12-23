"""Pins which demonstrably prevent the pinned piece from moving safely."""

import chess

from backend.evidence.ledger import _rays
from backend.evidence.motifs.base import LineContext, capture_gain, material_defence, name, responses
from backend.evidence.motifs.registry import motif
from backend.evidence.types import MotifEvidence, Pin


def _immobilised(board: chess.Board, actor: chess.Color, pin: Pin) -> bool:
    pinner, pinned, behind = map(chess.parse_square, (pin.pinner, pin.pinned, pin.behind))
    legal = list(board.generate_legal_moves(from_mask=chess.BB_SQUARES[pinned]))
    if pin.absolute:
        # The pin must eliminate at least one otherwise possible move, and
        # the piece must have no legal move even along the pin line.
        return (
            board.is_pinned(not actor, pinned) and not legal
            and any(not chess.BB_SQUARES[move.to_square] & chess.ray(pinner, behind)
                    for move in board.generate_pseudo_legal_moves(from_mask=chess.BB_SQUARES[pinned]))
        )
    if not legal:
        return False
    for move in legal:
        position = board.copy(stack=False)
        position.push(move)
        if position.piece_at(behind) != board.piece_at(behind):
            return False
        capture = chess.Move(pinner, behind)
        if position.piece_at(pinner) != board.piece_at(pinner) or (capture_gain(position, capture) or 0) <= 0:
            return False
    return True


@motif("pin")
def pin(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index, ply in enumerate(ctx.timeline.plies):
        before, after = ctx.boards[index:index + 2]
        actor = before.turn
        old = ctx.rays(index, actor)[0]
        new = ctx.rays(index + 1, actor)[0]
        for candidate in new:
            if candidate in old or not _immobilised(after, actor, candidate):
                if trace is not None:
                    ctx.reject(trace, 'pin', 'candidate in old or not _immobilised(after, actor, candidate)', ply_index=index)
                continue
            pinner, pinned, behind = map(chess.parse_square, (candidate.pinner, candidate.pinned, candidate.behind))
            between = chess.between(pinner, behind)

            def breaks_pin(move: chess.Move) -> bool:
                position = after.copy(stack=False)
                position.push(move)
                return candidate not in _rays(position, actor)[0]

            def attacks_pinner(move: chess.Move) -> bool:
                position = after.copy(stack=False)
                position.push(move)
                return position.piece_at(pinner) is None or bool(position.attackers(not actor, pinner))

            material_check = material_defence(after, [pinned, behind], baseline=before)

            def check(position: chess.Board, move: chess.Move) -> bool | None:
                material_result = material_check(position, move)
                if candidate in _rays(position, actor)[0]:
                    return False
                return material_result

            wins = ctx.swing_for(actor) > 0 and any(
                ctx.boards[later].turn == actor
                and ctx.timeline.plies[later].captured
                and chess.Move.from_uci(ctx.timeline.plies[later].uci).to_square in (pinned, behind)
                for later in range(index + 1, ctx.timeline.quiet_end_index)
            )
            pinned_name = chess.piece_name(after.piece_type_at(pinned))
            behind_name = chess.piece_name(after.piece_type_at(behind))
            return ctx.evidence(
                "pin", actor, index, [pinner, pinned, behind],
                [chess.piece_name(after.piece_type_at(pinner)), pinned_name, behind_name],
                {"pinner": candidate.pinner, "pinned": candidate.pinned, "behind": candidate.behind,
                 "absolute": candidate.absolute, "won_material": bool(wins)},
                [f"The {pinned_name} is under attack, with the {behind_name} directly behind it.",
                 "The pinned piece cannot move without exposing the king or a more valuable piece.",
                 "One of the pinned targets is taken." if wins else "The pin restricts movement without a demonstrated capture."],
                [responses(after, "unpin", breaks_pin, check),
                 responses(after, "interpose", lambda move: move.from_square != pinned and bool(chess.BB_SQUARES[move.to_square] & between), check),
                 responses(after, "attack the pinner", attacks_pinner, check)],
                f"The {pinned_name} on {name(pinned)} cannot move safely because of the {behind_name} on {name(behind)}.",
            )
    return None
