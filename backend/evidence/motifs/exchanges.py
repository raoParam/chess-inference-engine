"""Hanging pieces, losing exchanges, and missed material gains."""

import chess

from backend.evidence.motifs.base import LineContext, capture_gain, captures_square, material_defence, material_phrase, name, responses
from backend.evidence.motifs.registry import motif
from backend.evidence.timeline import MATERIAL_VALUES, see
from backend.evidence.types import MotifEvidence


def _wins_mate(ctx: LineContext, actor: chess.Color) -> bool:
    return ctx.boards[-1].is_checkmate() and ctx.boards[-1].turn != actor


def _capture_guard(before: chess.Board, move: chess.Move, reply: chess.Move) -> tuple[dict, list[str], list[str]]:
    """Identify the original target and the guard that actually recaptured."""
    victim = before.piece_at(move.to_square)
    if (victim is None or victim.color == before.turn or reply.to_square != move.to_square
            or reply.from_square not in before.attackers(victim.color, move.to_square)):
        return {}, [], []
    guard = before.piece_at(reply.from_square)
    if guard is None:
        return {}, [], []
    captured, defender = chess.piece_name(victim.piece_type), chess.piece_name(guard.piece_type)
    fact = f"The {defender} on {name(reply.from_square)} guards {name(move.to_square)}."
    return {
        "captured_piece": captured,
        "captured_square": name(move.to_square),
        "prior_defender": {"piece": defender, "square": name(reply.from_square)},
        "capture_defence_fact": fact,
    }, [fact], [captured, defender]


@motif("hanging_piece")
def hanging_piece(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index in range(len(ctx.timeline.plies) - 1):
        before, after, captured_board = ctx.boards[index:index + 3]
        move = chess.Move.from_uci(ctx.timeline.plies[index].uci)
        reply = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        actor = before.turn
        if ctx.verified.compensation.get(ctx.name) == ("white" if actor else "black"):
            if trace is not None:
                ctx.reject(trace, "hanging_piece", "PV sacrifice with engine compensation", ply_index=index)
            continue
        target = reply.to_square
        victim = after.piece_at(target)
        if not victim or victim.color != actor or not after.is_capture(reply):
            if trace is not None:
                ctx.reject(trace, 'hanging_piece', 'not victim or victim.color != actor or (not after.is_capture(reply))', ply_index=index)
            continue
        was_already_hanging = target != move.to_square and see(before, target, not actor) > 0
        if was_already_hanging:
            # Backward + forward check: if the reviewed move itself (ply 0 on the played
            # line) IGNORED a preexisting winning attack on an own piece and left it
            # capturable while the best move avoided losing at least as much material,
            # the move directly caused the piece loss by failing to save it.
            best_swing = (
                ctx.best.material_swing * (1 if ctx.boards[0].turn == actor else -1)
                if ctx.best.plies else None
            )
            ignored_immediate_threat = (
                ctx.name == "played"
                and index == 0
                and see(after, target, not actor) > 0
                and (best_swing is None or ctx.swing_for(actor) < best_swing)
            )
            if not ignored_immediate_threat:
                if trace is not None:
                    ctx.reject(trace, 'hanging_piece', 'target != move.to_square and see(before, target, not actor) > 0', ply_index=index)
                continue
        gain = capture_gain(after, reply)
        if gain is None or gain <= 0 or see(after, target, not actor) <= 0:
            if trace is not None:
                ctx.reject(trace, 'hanging_piece', 'gain is None or gain <= 0 or see(after, target, not actor) <= 0', ply_index=index)
            continue
        if captures_square(captured_board, target) or ctx.swing_for(actor) >= 0 or _wins_mate(ctx, actor) or captured_board.is_checkmate():
            if trace is not None:
                ctx.reject(trace, 'hanging_piece', 'captures_square(captured_board, target) or ctx.swing_for(actor) >= 0 or _wins_mate(ctx, actor) or captured_board.is_checkmate()', ply_index=index)
            continue
        captured_name = chess.piece_name(victim.piece_type)
        attacker = chess.piece_name(after.piece_type_at(reply.from_square))
        check = material_defence(captured_board, [target], baseline=after)
        guard_roles, guard_facts, guard_pieces = _capture_guard(before, move, reply)
        extra_roles: dict = {}
        extra_works: list[str] = []
        if guard_roles:
            before_victim = before.piece_at(move.to_square)
            captured_val = MATERIAL_VALUES.get(before_victim.piece_type, 0) if before_victim else 0
            lost_val = MATERIAL_VALUES.get(victim.piece_type, 0)
            # An equal trade (e.g. Nxd6 Rxd6+, Bxf4 Qxf4, Nxd5) or winning recapture
            # (e.g. dxe5 Qxe5 after Nxe5) is NOT a hanging piece lost by `move`.
            if lost_val <= captured_val:
                if trace is not None:
                    ctx.reject(
                        trace,
                        "hanging_piece",
                        f"equal or favorable recapture ({captured_name} val={lost_val} vs captured {guard_roles['captured_piece']} val={captured_val})",
                        ply_index=index,
                    )
                continue
            loss_fact = f"{before.san(move)} loses the {captured_name} for a {guard_roles['captured_piece']}."
        elif was_already_hanging:
            victim_owner = "White" if actor == chess.WHITE else "Black"
            attacker_owner = "Black" if actor == chess.WHITE else "White"
            extra_roles = {
                "ignored_threat": True,
                "preexisting_threat": True,
                "ignored_move": before.san(move),
            }
            extra_works = [
                f"{victim_owner}'s {captured_name} on {name(target)} was already attacked by {attacker_owner}'s {attacker} on {name(reply.from_square)}.",
                f"{before.san(move)} ignored the threat instead of saving the {captured_name}.",
            ]
            loss_fact = (
                f"{victim_owner}'s {captured_name} on {name(target)} was already attacked by "
                f"{attacker_owner}'s {attacker} on {name(reply.from_square)}; "
                f"{before.san(move)} ignores the threat and {after.san(reply)} wins "
                f"{material_phrase(gain, [captured_name])}."
            )
        else:
            loss_fact = f"The {attacker} on {name(reply.from_square)} can take the {captured_name} on {name(target)} for free."
        return ctx.evidence(
            "hanging_piece", actor, index, [target, reply.from_square],
            list(dict.fromkeys([captured_name, attacker, *guard_pieces])),
            {"hanging": name(target), "attacker": name(reply.from_square), **guard_roles, **extra_roles},
            [
                *guard_facts,
                *extra_works,
                f"{after.san(reply)} wins {material_phrase(gain, [captured_name])}.",
                "Nothing can take back on that square.",
            ],
            [responses(captured_board, "recapture", lambda candidate: candidate.to_square == target and captured_board.is_capture(candidate), check),
             responses(captured_board, "counter-check", captured_board.gives_check, check)],
            loss_fact,
        )
    return None


@motif("bad_exchange")
def bad_exchange(ctx: LineContext, trace=None) -> MotifEvidence | None:
    for index, ply in enumerate(ctx.timeline.plies[:-1]):
        before, after = ctx.boards[index:index + 2]
        move = chess.Move.from_uci(ply.uci)
        reply = chess.Move.from_uci(ctx.timeline.plies[index + 1].uci)
        actor = before.turn
        if ctx.verified.compensation.get(ctx.name) == ("white" if actor else "black"):
            if trace is not None:
                ctx.reject(trace, "bad_exchange", "PV sacrifice with engine compensation", ply_index=index)
            continue
        if not before.is_capture(move) or reply.to_square != move.to_square or not after.is_capture(reply):
            if trace is not None:
                ctx.reject(trace, 'bad_exchange', 'not before.is_capture(move) or reply.to_square != move.to_square or (not after.is_capture(reply))', ply_index=index)
            continue
        gain = capture_gain(before, move)
        if gain is None or gain >= 0 or ctx.swing_for(actor) >= 0 or _wins_mate(ctx, actor):
            if trace is not None:
                ctx.reject(trace, 'bad_exchange', 'gain is None or gain >= 0 or ctx.swing_for(actor) >= 0 or _wins_mate(ctx, actor)', ply_index=index)
            continue
        # A previous SEE opportunity can use another attacker. Evaluate the actual capture too.
        if see(before, move.to_square, actor) >= 0:
            # Explicit exchange accounting still uses SEE for the opponent's reply.
            if see(after, move.to_square, not actor) <= 0:
                if trace is not None:
                    ctx.reject(trace, 'bad_exchange', 'see(after, move.to_square, not actor) <= 0', ply_index=index)
                continue
        check = material_defence(after, [move.to_square], baseline=before)
        guard_roles, guard_facts, guard_pieces = _capture_guard(before, move, reply)
        return ctx.evidence(
            "bad_exchange", actor, index, [move.from_square, move.to_square, reply.from_square],
            list(dict.fromkeys([ply.piece, ply.captured or "pawn", *guard_pieces, chess.piece_name(after.piece_type_at(reply.from_square))])),
            {"capture": ply.san, "recapture": after.san(reply), **guard_roles},
            [*guard_facts, f"That capture costs {material_phrase(-gain)}.",
             f"The next move {after.san(reply)} recaptures on {name(move.to_square)}.",
             f"After the exchanges, {material_phrase(-ctx.swing_for(actor))} are lost."],
            [responses(after, "recapture", lambda candidate: candidate.to_square == move.to_square and after.is_capture(candidate), check),
             responses(after, "counter-check", after.gives_check, check)],
            f"{ply.san} starts a losing exchange on {name(move.to_square)}.",
        )
    return None


@motif("missed_capture")
def missed_capture(ctx: LineContext, trace=None) -> MotifEvidence | None:
    if ctx.name != "best" or ctx.verified.best_line[0] == ctx.verified.pack.move_uci:
        if trace is not None:
            ctx.reject(trace, 'missed_capture', "ctx.name != 'best' or ctx.verified.best_line[0] == ctx.verified.pack.move_uci")
        return None
    if ctx.best.material_swing <= 0 or ctx.played.material_swing >= ctx.best.material_swing or ctx.boards[-1].is_checkmate():
        if trace is not None:
            ctx.reject(trace, 'missed_capture', 'ctx.best.material_swing <= 0 or ctx.played.material_swing >= ctx.best.material_swing or ctx.boards[-1].is_checkmate()')
        return None
    board, after = ctx.boards[:2]
    move = chess.Move.from_uci(ctx.verified.best_line[0])
    gain = capture_gain(board, move)
    if gain is None or gain <= 0 or see(board, move.to_square, board.turn) <= 0:
        if trace is not None:
            ctx.reject(trace, 'missed_capture', 'gain is None or gain <= 0 or see(board, move.to_square, board.turn) <= 0')
        return None
    ply = ctx.timeline.plies[0]
    check = material_defence(after, [move.to_square], baseline=board)
    captured = ply.captured or "pawn"
    played_clause = (
        f"while the played move wins {material_phrase(ctx.played.material_swing)}."
        if ctx.played.material_swing > 0
        else "while the played move gains nothing."
    )
    return ctx.evidence(
        "missed_capture", board.turn, 0, [move.from_square, move.to_square],
        [ply.piece, ply.captured or "pawn"],
        {"capture": ply.san, "target": name(move.to_square)},
        [f"This capture wins {material_phrase(gain, [captured])}.",
         f"The better move wins {material_phrase(ctx.best.material_swing, [captured])}, {played_clause}"],
        [responses(after, "recapture", lambda candidate: candidate.to_square == move.to_square and after.is_capture(candidate), check),
         responses(after, "counter-check", after.gives_check, check)],
        f"{ply.san} would have won the {ply.captured or 'pawn'} on {name(move.to_square)}.",
    )
