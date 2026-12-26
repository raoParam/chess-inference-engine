"""Forcing intermediate moves, repeated checks and exposed back ranks."""

import chess

from backend.evidence.motifs.base import (
    LineContext, captures_square, checking_defence, combine_defences,
    material_defence, mate_defence, name, responses,
)
from backend.evidence.motifs.registry import motif
from backend.evidence.types import MotifEvidence


@motif("zwischenzug")
def zwischenzug(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(0, len(ctx.timeline.plies) - 2):
        if index == 0:
            if ctx.name == "threat" or ctx.prior_move is None:
                if trace is not None:
                    ctx.reject(trace, 'zwischenzug', 'missing verified prior capture history for root move', ply_index=index)
                continue
            previous, capture = ctx.prior_move
            before, after, reply = ctx.boards[0:3]
        else:
            previous, before, after, reply = ctx.boards[index - 1:index + 3]
            capture = chess.Move.from_uci(ctx.timeline.plies[index - 1].uci)
        actor = before.turn
        intermediate = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        recapture = chess.Move.from_uci(ctx.timeline.plies[index + 2].uci)
        square = capture.to_square
        if not previous.is_capture(capture) or not captures_square(before, square):
            if trace is not None:
                ctx.reject(trace, 'zwischenzug', 'not previous.is_capture(capture) or not captures_square(before, square)', ply_index=index)
            continue
        if intermediate.to_square == square or not after.is_check():
            if trace is not None:
                ctx.reject(trace, 'zwischenzug', 'intermediate.to_square == square or not after.is_check()', ply_index=index)
            continue
        if recapture.to_square != square or not reply.is_capture(recapture):
            if trace is not None:
                ctx.reject(trace, 'zwischenzug', 'recapture.to_square != square or not reply.is_capture(recapture)', ply_index=index)
            continue
        if reply.piece_at(square) != before.piece_at(square) or ctx.swing_for(actor) < 0:
            if trace is not None:
                ctx.reject(trace, 'zwischenzug', 'reply.piece_at(square) != before.piece_at(square) or ctx.swing_for(actor) < 0', ply_index=index)
            continue
        check = combine_defences(material_defence(after, [square], baseline=before), mate_defence)
        checkers = list(after.checkers())
        king_sq = after.king(after.turn)
        roles = {
            "intermediate": before.san(intermediate),
            "recapture": reply.san(recapture),
            "target_square": name(square),
            "king": name(king_sq) if king_sq is not None else "",
        }
        if checkers:
            roles["checker"] = name(checkers[0])
        return ctx.evidence(
            "zwischenzug", actor, index, [intermediate.from_square, intermediate.to_square, square],
            [ctx.timeline.plies[index].piece, ctx.timeline.plies[index + 2].piece],
            roles,
            ["A legal immediate recapture was available.",
             "The player first delivers check, requiring a legal response.",
             f"After that response, {reply.san(recapture)} takes back the piece that made the first capture."],
            [responses(after, "king flight", lambda move: move.from_square == after.king(after.turn), check),
             responses(after, "capture checker", after.is_capture, check),
             responses(after, "interpose", lambda move: move.from_square != after.king(after.turn) and not after.is_capture(move), check)],
            f"{before.san(intermediate)} is an intermediate check before the recapture on {name(square)}.",
        )
    return None


@motif("perpetual_check")
def perpetual_check(ctx: LineContext, trace=None) -> MotifEvidence | None:
    final = ctx.boards[-1]
    if not final.is_repetition(3):
        if trace is not None:
            ctx.reject(trace, 'perpetual_check', 'not final.is_repetition(3)')
        return None
    repeated = [index for index, board in enumerate(ctx.boards) if board.epd() == final.epd()]
    first = repeated[-3]
    for actor in (chess.WHITE, chess.BLACK):
        checks = [index for index in range(first, len(ctx.timeline.plies)) if ctx.boards[index].turn == actor]
        if len(checks) < 3 or not all(ctx.timeline.plies[index].is_check for index in checks):
            if trace is not None:
                ctx.reject(trace, 'perpetual_check', 'len(checks) < 3 or not all((ctx.timeline.plies[index].is_check for index in checks))')
            continue
        checked = ctx.boards[checks[0] + 1]
        king = checked.king(checked.turn)
        return ctx.evidence(
            "perpetual_check", actor, checks[0], [king, *list(checked.checkers())],
            ["king", ctx.timeline.plies[checks[0]].piece],
            {"repeated_position": final.epd(), "checking_plies": checks},
            ["The same position occurs three times.",
             "On every move in the repeated segment this side gives check."],
            [responses(checked, "king flight", lambda move: move.from_square == king, checking_defence),
             responses(checked, "capture", checked.is_capture, checking_defence),
             responses(checked, "block", lambda move: move.from_square != king and not checked.is_capture(move), checking_defence)],
            "Repeated checks reach a threefold-repetition draw claim in the demonstrated line.",
        )
    return None


@motif("back_rank_weakness")
def back_rank_weakness(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index, ply in enumerate(ctx.timeline.plies):
        after = ctx.boards[index + 1]
        if not after.is_check():
            if trace is not None:
                ctx.reject(trace, 'back_rank_weakness', 'not after.is_check()', ply_index=index)
            continue
        king = after.king(after.turn)
        rank = chess.square_rank(king)
        if rank != (0 if after.turn else 7):
            if trace is not None:
                ctx.reject(trace, 'back_rank_weakness', 'rank != (0 if after.turn else 7)', ply_index=index)
            continue
        heavy = [sq for sq in after.checkers() if chess.square_rank(sq) == rank and
                 after.piece_type_at(sq) in (chess.ROOK, chess.QUEEN)]
        if not heavy:
            if trace is not None:
                ctx.reject(trace, 'back_rank_weakness', 'not heavy', ply_index=index)
            continue
        forward = rank + (1 if after.turn else -1)
        shield = [chess.square(file, forward) for file in range(max(0, chess.square_file(king) - 1), min(8, chess.square_file(king) + 2))]
        if not all(after.piece_at(square) == chess.Piece(chess.PAWN, after.turn) for square in shield):
            if trace is not None:
                ctx.reject(trace, 'back_rank_weakness', 'not all((after.piece_at(square) == chess.Piece(chess.PAWN, after.turn) for square in shield))', ply_index=index)
            continue
        checker = heavy[0]
        return ctx.evidence(
            "back_rank_weakness", not after.turn, index, [king, checker, *shield],
            ["king", chess.piece_name(after.piece_type_at(checker)), "pawn"],
            {"king": name(king), "heavy_piece": name(checker), "blocked_flights": [name(sq) for sq in shield]},
            ["The rook or queen checks along the back rank.",
             "Every forward flight square is occupied by the king's own pawns."],
            [responses(after, "king flight", lambda move: move.from_square == king, mate_defence),
             responses(after, "capture checker", lambda move: move.to_square == checker and after.is_capture(move), mate_defence),
             responses(after, "interpose", lambda move: move.from_square != king and not after.is_capture(move), mate_defence)],
            f"The king on {name(king)} has no forward escape from the heavy-piece check.",
        )
    return None
