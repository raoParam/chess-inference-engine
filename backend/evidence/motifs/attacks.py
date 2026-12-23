"""Attacking compensation verified using the annotated continuation."""
from dataclasses import replace

import chess

from backend.evidence.annotate import king_lines
from backend.evidence.ledger import _files, _king_zone
from backend.evidence.motifs.base import LineContext
from backend.evidence.motifs.registry import motif
from backend.evidence.timeline import see
from backend.evidence.motifs.base import _ep
from backend.inference.classifier import expected_points


def _attack(ctx, identifier, trace, require_fork=False):
    notes = ctx.reply_notes
    for index, note in enumerate(notes):
        if note.side == ("white" if ctx.mover else "black") or "sacrifice" not in note.tags:
            continue
        following = notes[index + 1:]
        checks = any("check" in step.tags and step.side == note.side for step in following)
        follow_double = any("double_attack" in step.tags and step.side == note.side for step in following)
        double = "double_attack" in note.tags or follow_double
        displaced = any("king_displaced" in step.tags and step.side != note.side for step in following)
        if not ((checks and follow_double and "double_attack" in note.tags) if require_fork else ((checks or "check" in note.tags or double) and displaced)):
            if trace is not None:
                ctx.reject(trace, identifier, "Sacrifice lacks the required follow-up check, double attack or displaced king", ply_index=index + 1)
            continue
        move = chess.Move.from_uci(note.uci)
        result = ctx.evidence(identifier, not ctx.mover, index + 1, [move.to_square],
                              [note.tags["sacrifice"], "king"], {}, ["The offered piece can be captured for material gain.",
                              "The reply line verifies follow-up checks." if require_fork else "The reply line verifies an attack against a displaced king."], [],
                              f"{note.san} sacrifices the {note.tags['sacrifice']} to attack the king.")
        return replace(result, impact=replace(result.impact, material_swing=0, mate_in=None), certainty=min(.8, result.certainty))
    return None


@motif("forcing_attack")
def forcing_attack(ctx: LineContext, trace=None):
    return _attack(ctx, "forcing_attack", trace)


@motif("sacrificial_fork")
def sacrificial_fork(ctx: LineContext, trace=None):
    return _attack(ctx, "sacrificial_fork", trace, require_fork=True)


@motif("exposed_king")
def exposed_king(ctx: LineContext, trace=None):
    if ctx.name != "played" or len(ctx.boards) < 3:
        return None
    actor = not ctx.mover
    start = ctx.boards[0]
    def exposed(board):
        zone = _king_zone(board, ctx.mover, _files(board, ctx.mover))
        attackers = {square for origins in zone.attackers_on_zone.values() for square in origins}
        unsafe = zone.pawn_shield_count == 0 or (zone.king_in_centre and not any(zone.castling_rights.values()))
        return unsafe and (len(attackers) >= 2 or bool(king_lines(board, ctx.mover)))
    index = next((i for i, board in enumerate(ctx.boards[1:8], 1) if not board.is_checkmate() and exposed(board)), None)
    if index is None or ctx.boards[-1].is_checkmate() or exposed(start):
        if trace is not None:
            ctx.reject(trace, "exposed_king", "No newly exposed king under multiple attacks or slider pressure")
        return None
    end = ctx.boards[index]
    king = end.king(ctx.mover)
    result = ctx.evidence("exposed_king", actor, index - 1, [king], ["king"], {},
                                ["The king lacks shelter and enemy pieces attack its zone."], [],
                                f"The king on {chess.square_name(king)} is exposed to attack." + (" It has lost castling rights." if start.has_castling_rights(ctx.mover) and not end.has_castling_rights(ctx.mover) else ""))
    return replace(result, certainty=min(.8, result.certainty))


@motif("weak_pawn_by_see")
def weak_pawn_by_see(ctx: LineContext, trace=None):
    if ctx.name != "played" or len(ctx.boards) < 2:
        return None
    before, board = ctx.boards[:2]
    actor = not ctx.mover
    for square in board.pieces(chess.PAWN, ctx.mover):
        attackers = list(board.attackers(actor, square))
        defenders = list(board.attackers(ctx.mover, square))
        if len(attackers) < 2 or len(defenders) != 1 or see(board, square, actor) <= 0 or see(before, square, actor) > 0:
            continue
        pieces = [chess.piece_name(board.piece_type_at(sq)) for sq in attackers]
        defender = chess.piece_name(board.piece_type_at(defenders[0]))
        fact = f"The {chess.square_name(square)} pawn is attacked by " + " and ".join("the " + piece for piece in pieces) + f", defended only by the {defender}, and can be won."
        return ctx.evidence("weak_pawn_by_see", actor, 0, [square, *attackers, *defenders], ["pawn", *pieces, defender], {}, [fact], [], fact)
    if trace is not None:
        ctx.reject(trace, "weak_pawn_by_see", "No newly vulnerable pawn with positive SEE, multiple attackers and one defender")
    return None


@motif("king_hunt")
def king_hunt(ctx: LineContext, trace=None):
    if ctx.name != "played" or ctx.boards[-1].is_checkmate():
        return None
    reply = ctx.timeline.plies[1:7]
    end = ctx.boards[1 + len(reply)]
    for side in (chess.WHITE, chess.BLACK):
        actor_name = "white" if side else "black"
        checks = [i + 1 for i, ply in enumerate(reply) if ply.side == actor_name and ply.is_check]
        if len(checks) < 2:
            continue
        zone = _king_zone(end, not side, _files(end, not side))
        if not (zone.pawn_shield_count == 0 or (zone.king_in_centre and not any(zone.castling_rights.values()))):
            continue
        root = ctx.verified.pack.before_lines[0] if ctx.verified.pack.before_lines else None
        played = ctx.verified.played_eval
        rating = ctx.verified.pack.player_rating
        if root is None or root.cp is None or played is None:
            continue
        material_delta = ctx.swing_for(side)
        material_ep = expected_points(root.cp / 100 + material_delta * (1 if side else -1), side, rating)
        evaluation = _ep(played, side, rating)
        if evaluation is None or evaluation <= material_ep:
            continue
        king = end.king(not side)
        fact = f"The checks chase the king to {chess.square_name(king)}, where it lacks shelter."
        if not any(zone.castling_rights.values()):
            fact += " The king has lost castling rights."
        return ctx.evidence("king_hunt", side, checks[0], [king], ["king"],
                            {"king_square": chess.square_name(king), "castling_lost": not any(zone.castling_rights.values())},
                            [fact], [], fact)
    return None
