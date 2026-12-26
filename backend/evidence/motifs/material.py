"""Concrete trapping, desperate exchanges, sacrifices and promotion threats."""

import chess

from backend.evidence.motifs.base import (
    LineContext, capture_gain, combine_defences, material_defence, material_phrase,
    mate_defence, name, promotion_defence, responses, value,
)
from backend.evidence.motifs.registry import motif
from backend.evidence.timeline import material_balance, see
from backend.evidence.types import MotifEvidence


def _escape_values(board: chess.Board, square: chess.Square) -> list[tuple[chess.Move, int]]:
    """Static net losses after each legal move by a threatened piece."""
    results = []
    for move in board.generate_legal_moves(from_mask=chess.BB_SQUARES[square]):
        captured = board.piece_at(move.to_square)
        captured_value = value(captured) if captured else 0
        position = board.copy(stack=False)
        position.push(move)
        loss = see(position, move.to_square, position.turn) - captured_value
        results.append((move, loss))
    return results


@motif("trapped_piece")
def trapped_piece(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 2):
        before, after, reply = ctx.boards[index:index + 3]
        actor = before.turn
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        response = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        capture = chess.Move.from_uci(ctx.timeline.plies[index + 2].uci)
        if ctx.swing_for(actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'trapped_piece', 'ctx.swing_for(actor) <= 0', ply_index=index)
            continue
        for target in after.attacks(move.to_square):
            piece = after.piece_at(target)
            if not piece or piece.color == actor or piece.piece_type in (chess.PAWN, chess.KING):
                if trace is not None:
                    ctx.reject(trace, 'trapped_piece', 'not piece or piece.color == actor or piece.piece_type in (chess.PAWN, chess.KING)', ply_index=index)
                continue
            if target in before.attacks(move.from_square) or see(after, target, actor) <= 0:
                if trace is not None:
                    ctx.reject(trace, 'trapped_piece', 'target in before.attacks(move.from_square) or see(after, target, actor) <= 0', ply_index=index)
                continue
            escapes = _escape_values(after, target)
            if not escapes or any(loss <= 0 for _, loss in escapes):
                if trace is not None:
                    ctx.reject(trace, 'trapped_piece', 'not escapes or any((loss <= 0 for _, loss in escapes))', ply_index=index)
                continue
            target_after = response.to_square if response.from_square == target else target
            if capture.to_square != target_after or (capture_gain(reply, capture) or 0) <= 0:
                if trace is not None:
                    ctx.reject(trace, 'trapped_piece', 'capture.to_square != target_after or (capture_gain(reply, capture) or 0) <= 0', ply_index=index)
                continue
            piece_name = chess.piece_name(piece.piece_type)
            check = material_defence(after, [target])
            return ctx.evidence(
                "trapped_piece", actor, index, [move.to_square, target, target_after],
                [ctx.timeline.plies[index].piece, piece_name],
                {"trapped": name(target), "attacker": name(move.to_square), "escapes_tested": [after.san(m) for m, _ in escapes]},
                ["The attacked piece can be won.",
                 "Every move by the attacked piece still leaves it vulnerable to a winning capture.",
                 f"{reply.san(capture)} wins it."],
                [responses(after, "move the trapped piece", lambda m: m.from_square == target, check),
                 responses(after, "capture the attacker", lambda m: m.to_square == move.to_square and after.is_capture(m), check),
                 responses(after, "counter-check", after.gives_check, check)],
                f"The {piece_name} on {name(target)} has no safe retreat and is taken.",
            )
    return None


@motif("desperado")
def desperado(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 1):
        before, after = ctx.boards[index:index + 2]
        actor = before.turn
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        reply = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        if not before.is_capture(move) or not after.is_capture(reply) or reply.to_square != move.to_square:
            if trace is not None:
                ctx.reject(trace, 'desperado', 'not before.is_capture(move) or not after.is_capture(reply) or reply.to_square != move.to_square', ply_index=index)
            continue
        victim = before.piece_at(move.from_square)
        captured = before.piece_at(move.to_square)
        if not captured or victim.piece_type in (chess.PAWN, chess.KING) or see(before, move.from_square, not actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'desperado', 'not captured or victim.piece_type in (chess.PAWN, chess.KING) or see(before, move.from_square, not actor) <= 0', ply_index=index)
            continue
        if ctx.swing_for(actor) >= 0 or (capture_gain(before, move) or 0) >= 0:
            if trace is not None:
                ctx.reject(trace, 'desperado', 'ctx.swing_for(actor) >= 0 or (capture_gain(before, move) or 0) >= 0', ply_index=index)
            continue
        escapes = _escape_values(before, move.from_square)
        if not escapes or any(loss <= 0 for _, loss in escapes):
            if trace is not None:
                ctx.reject(trace, 'desperado', 'not escapes or any((loss <= 0 for _, loss in escapes))', ply_index=index)
            continue
        check = material_defence(after, [move.to_square], baseline=before)
        return ctx.evidence(
            "desperado", actor, index, [move.from_square, move.to_square, reply.from_square],
            [chess.piece_name(victim.piece_type), chess.piece_name(captured.piece_type)],
            {"threatened_piece": name(move.from_square), "captured": name(move.to_square)},
            ["The threatened piece loses material wherever it moves.",
             f"The threatened piece takes {material_phrase(value(captured), [chess.piece_name(captured.piece_type)])} before it is recaptured."],
            [responses(after, "recapture", lambda candidate: candidate.to_square == move.to_square and after.is_capture(candidate), check)],
            f"{before.san(move)} takes material before the trapped piece is lost.",
        )
    return None


@motif("sacrifice")
def sacrifice(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 1):
        before, after, paid = ctx.boards[index:index + 3]
        actor = before.turn
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        reply = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        if reply.to_square != move.to_square or not after.is_capture(reply):
            if trace is not None:
                ctx.reject(trace, 'sacrifice', 'reply.to_square != move.to_square or not after.is_capture(reply)', ply_index=index)
            continue
        initial = material_balance(before, actor)
        cost = initial - material_balance(paid, actor)
        if cost <= 0:
            if trace is not None:
                ctx.reject(trace, 'sacrifice', 'cost <= 0', ply_index=index)
            continue
        quiet = ctx.boards[ctx.timeline.quiet_end_index]
        recovered = material_balance(quiet, actor) >= initial
        mates = ctx.boards[-1].is_checkmate() and ctx.boards[-1].turn != actor
        if not recovered and not mates:
            # A losing move alone cannot establish that the material was intentionally sacrificed.
            if trace is not None:
                ctx.reject(trace, 'sacrifice', 'not recovered and (not mates)', ply_index=index)
            continue
        piece = before.piece_at(move.from_square)
        captured = before.piece_at(move.to_square)
        kind = "pawn" if piece.piece_type == chess.PAWN else "exchange" if (
            piece.piece_type == chess.ROOK and captured and captured.piece_type in (chess.KNIGHT, chess.BISHOP)
        ) else "piece"
        future_targets = [
            chess.Move.from_uci(ply.uci).to_square
            for later, ply in enumerate(ctx.timeline.plies[index + 2:ctx.timeline.quiet_end_index], index + 2)
            if ctx.boards[later].turn == actor and ply.captured
        ]
        check = material_defence(after, [move.to_square, *future_targets], baseline=before)
        if mates:
            check = combine_defences(check, mate_defence)
        return ctx.evidence(
            "sacrifice", actor, index, [move.from_square, move.to_square, reply.from_square],
            [chess.piece_name(piece.piece_type)],
            {"type": kind, "sound": True, "material_paid": cost, "recovered": recovered, "mate": mates},
            [f"The opponent takes the offered piece, costing {material_phrase(cost, [chess.piece_name(piece.piece_type)])}.",
             "The attack ends in checkmate." if mates else "The ensuing captures win back at least as much as was offered."],
            [responses(after, "accept sacrifice", lambda candidate: candidate.to_square == move.to_square and after.is_capture(candidate), check),
             responses(after, "decline sacrifice", lambda candidate: candidate.to_square != move.to_square, check)],
            f"{before.san(move)} offers material that the demonstrated line {'converts into mate' if mates else 'recovers'}.",
        )
    return None


@motif("promotion_threat")
def promotion_threat(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 2):
        before, after = ctx.boards[index:index + 2]
        actor = before.turn
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        promote = chess.Move.from_uci(ctx.timeline.plies[index + 2].uci)
        is_push_to_seventh = (
            before.piece_type_at(move.from_square) == chess.PAWN
            and chess.square_rank(move.to_square) == (6 if actor else 1)
            and promote.from_square == move.to_square
            and bool(promote.promotion)
        )
        is_preexisting_pawn = (
            bool(promote.promotion)
            and before.piece_at(promote.from_square) == chess.Piece(chess.PAWN, actor)
            and after.piece_at(promote.from_square) == chess.Piece(chess.PAWN, actor)
            and chess.square_rank(promote.from_square) == (6 if actor else 1)
        )
        if not is_push_to_seventh and not is_preexisting_pawn:
            if trace is not None:
                ctx.reject(trace, 'promotion_threat', 'move neither pushes a pawn to the promotion rank nor precedes promotion of a preexisting 7th/2nd-rank pawn', ply_index=index)
            continue
        final = ctx.boards[index + 3]
        if final.piece_type_at(promote.to_square) != promote.promotion:
            if trace is not None:
                ctx.reject(trace, 'promotion_threat', 'final.piece_type_at(promote.to_square) != promote.promotion', ply_index=index)
            continue
        pawn = promote.from_square
        destination = promote.to_square
        check = promotion_defence(pawn)
        if is_preexisting_pawn and not is_push_to_seventh:
            # Verify whether `move` ACTUALLY added support to the promotion square or pawn
            # rather than assuming temporal adjacency means causation!
            defenders_before = len(before.attackers(actor, destination)) + len(before.attackers(actor, pawn))
            defenders_after = len(after.attackers(actor, destination)) + len(after.attackers(actor, pawn))
            move_san = before.san(move)
            promo_san = ctx.timeline.plies[index + 2].san
            if defenders_after > defenders_before:
                return ctx.evidence(
                    "supports_promotion", actor, index, [move.to_square, pawn, destination],
                    [ctx.timeline.plies[index].piece, "pawn", chess.piece_name(promote.promotion)],
                    {"pawn": name(pawn), "promotion_square": name(destination),
                     "supporter": name(move.to_square), "support_move": move_san, "preexisting": True},
                    [f"The pawn on {name(pawn)} is already one step from {name(destination)}.",
                     f"{move_san} adds protection for promotion, and {promo_san} promotes."],
                    [responses(after, "block the promotion square", lambda candidate: candidate.to_square == destination, check),
                     responses(after, "capture the pawn", lambda candidate: candidate.to_square == pawn and after.is_capture(candidate), check),
                     responses(after, "counter-check", after.gives_check, check)],
                    f"{move_san} adds support for the {name(pawn)} pawn promoting on {name(destination)} with {promo_san}.",
                )
            return ctx.evidence(
                "preexisting_promotion_threat", actor, index, [pawn, destination],
                ["pawn", chess.piece_name(promote.promotion)],
                {"pawn": name(pawn), "promotion_square": name(destination), "preexisting": True},
                [f"The pawn on {name(pawn)} was already threatening to promote on {name(destination)}.",
                 f"{promo_san} promotes if the square is not blockaded."],
                [responses(after, "block the promotion square", lambda candidate: candidate.to_square == destination, check),
                 responses(after, "capture the pawn", lambda candidate: candidate.to_square == pawn and after.is_capture(candidate), check),
                 responses(after, "counter-check", after.gives_check, check)],
                f"The {name(pawn)} pawn already threatens promotion on {name(destination)} ({promo_san}).",
            )
        return ctx.evidence(
            "promotion_threat", actor, index, [pawn, destination], ["pawn", chess.piece_name(promote.promotion)],
            {"pawn": name(pawn), "promotion_square": name(destination)},
            ["The pawn is one step from promotion.",
             f"The pawn next promotes with {ctx.timeline.plies[index + 2].san}."],
            [responses(after, "capture the pawn", lambda candidate: candidate.to_square == pawn and after.is_capture(candidate), check),
             responses(after, "block the promotion square", lambda candidate: candidate.to_square == destination, check),
             responses(after, "counter-check", after.gives_check, check)],
            f"The pawn on {name(pawn)} threatens promotion and promotes on {name(destination)}.",
        )
    return None
