"""Generic mate evidence from a legal replay, without pattern names."""

import chess

from backend.evidence.motifs.base import LineContext, mate_defence, name, responses
from backend.evidence.motifs.registry import motif
from backend.evidence.types import MotifEvidence


def _kind(ctx: LineContext) -> str | None:
    terminal = ctx.boards[-1]
    if not terminal.is_checkmate():
        return None
    if terminal.turn == ctx.mover:
        return "mate_against"
    if ctx.name == "best" and not (ctx.played.plies and ctx.played.plies[-1].is_mate and
                                    ctx.played.plies[-1].side == ("white" if ctx.mover else "black")):
        return "missed_mate"
    return "mate_played"


def _mate(ctx: LineContext, kind: str, trace=None) -> MotifEvidence | None:
    if _kind(ctx) != kind:
        if trace is not None:
            ctx.reject(trace, kind, '_kind(ctx) != kind')
        return None
    board = ctx.boards[-1]
    king = board.king(board.turn)
    checkers = list(board.checkers())
    mating_pieces = [board.piece_at(square).symbol().lower() for square in checkers]
    ply = ctx.timeline.plies[-1]
    winner = not board.turn
    counters = [
        responses(board, "king flight", lambda move: move.from_square == king, mate_defence),
        responses(board, "capture", board.is_capture, mate_defence),
        responses(board, "block", lambda move: move.from_square != king and not board.is_capture(move), mate_defence),
    ]
    if len(ctx.boards) >= 3:
        # The final defensive turn can have legal options that still allow mate in one.
        last_defence = ctx.boards[-3]
        counters.append(responses(last_defence, "prevent mate in one", lambda _move: True, mate_defence))
    return ctx.evidence(
        kind, winner, len(ctx.timeline.plies) - 1, [king, *checkers],
        ["king", *[chess.piece_name(board.piece_type_at(square)) for square in checkers]],
        {"king": name(king), "checkers": [name(square) for square in checkers], "mating_move": ply.san,
         "checking_piece_symbols": mating_pieces},
        ["The final check is checkmate.",
         f"The king on {name(king)} has nowhere to go."],
        counters,
        f"{ply.san} checkmates the king on {name(king)}.",
    )


@motif("mate_against")
def mate_against(ctx: LineContext, trace=None) -> MotifEvidence | None:
    return _mate(ctx, "mate_against", trace)


@motif("mate_played")
def mate_played(ctx: LineContext, trace=None) -> MotifEvidence | None:
    return _mate(ctx, "mate_played", trace)


@motif("missed_mate")
def missed_mate(ctx: LineContext, trace=None) -> MotifEvidence | None:
    return _mate(ctx, "missed_mate", trace)
