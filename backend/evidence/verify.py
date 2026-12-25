"""Verify supplied positions and continuations using chess rules."""

from dataclasses import replace

import chess

from backend.evidence.config import (
    MAX_AFTER_LINES, MAX_BEFORE_LINES, MAX_CP, MAX_PV_PLIES, MIN_DEPTH,
)
from backend.evidence.types import EvidencePack, Line, Threat, VerifiedPack
from backend.evidence.timeline import material_balance, replay
from backend.inference.classifier import expected_points


def _line_points(line: Line, side: chess.Color, rating: int | None) -> float | None:
    if line.mate:
        return float((line.mate > 0) == side)
    if line.cp is not None:
        return expected_points(line.cp / 100, side, rating)
    return None


def _board(fen: str) -> chess.Board:
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise ValueError("Invalid FEN") from exc
    if not board.is_valid():
        raise ValueError("Invalid FEN position")
    return board


def _verify_line(root: chess.Board, line: Line, location: str, warnings: list[str]) -> tuple[Line, bool]:
    board = root.copy(stack=False)
    valid_pv: list[str] = []
    mate_ply = 0 if board.is_checkmate() else None
    truncated = False
    if len(line.pv) > MAX_PV_PLIES:
        warnings.append(f"pv_limit:{location}")
        truncated = True
    for uci in line.pv[:MAX_PV_PLIES]:
        try:
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                raise ValueError("Illegal PV move")
        except ValueError:
            warnings.append(f"illegal_pv:{location}:{len(valid_pv)}")
            truncated = True
            break
        board.push(move)
        valid_pv.append(uci)
        if board.is_checkmate():
            mate_ply = len(valid_pv)

    cp = None if line.cp is None else max(-MAX_CP, min(MAX_CP, line.cp))
    if cp != line.cp:
        warnings.append(f"cp_clamped:{location}")
    mate = line.mate
    mate_verified = False
    if mate is not None:
        if mate == 0:
            valid_mate = mate_ply == 0
            mate_verified = valid_mate
        else:
            # When the mating side moves first, mate-in-N takes at most 2*N - 1 plies.
            # When the defending side moves first (e.g. after a check such as 28.Qg4+),
            # mate-in-N takes up to 2*N plies (defender's reply + mating side's N moves).
            mating_side = mate > 0
            max_plies = (2 * abs(mate) - 1) if root.turn == mating_side else (2 * abs(mate))
            valid_mate = (
                mate_ply is not None
                and 0 < mate_ply <= max_plies
                and board.turn != mating_side
            )
            mate_verified = valid_mate
            if not valid_mate:
                # Contradicted if mate occurred for the wrong side, draw/stalemate reached,
                # or full PV didn't mate within the theoretical bound.
                wrong_winner = mate_ply is not None and board.turn == mating_side
                is_draw = board.is_stalemate() or board.is_insufficient_material()
                pv_exceeds_bound = len(valid_pv) >= max_plies and mate_ply is None
                if not wrong_winner and not is_draw and (truncated or (mate_ply is None and len(valid_pv) > 0 and not pv_exceeds_bound)):
                    # PV is legally consistent so far but shorter than mate bound: keep mate score
                    # with an explicit truncated warning ONLY when cp is absent or matches sign.
                    if cp is None or (cp > 0) == mating_side:
                        warnings.append(f"mate_truncated:{location}")
                        valid_mate = True
        if not valid_mate:
            mate = None
            warnings.append(f"mate_unverified:{location}")

    if line.depth < MIN_DEPTH:
        warnings.append("shallow")
    pv_complete = not truncated and (mate is None or mate_verified)
    return replace(
        line,
        cp=cp,
        mate=mate,
        pv=valid_pv,
        mate_verified=mate_verified,
        pv_complete=pv_complete,
    ), mate_verified


def verify_pack(pack: EvidencePack) -> VerifiedPack:
    """Validate the root and played move, then sanitize all submitted lines."""
    before = _board(pack.fen_before)
    try:
        move = chess.Move.from_uci(pack.move_uci)
        if move not in before.legal_moves:
            raise ValueError
    except ValueError as exc:
        raise ValueError("Illegal played move") from exc
    after = before.copy(stack=False)
    after.push(move)

    warnings: list[str] = []
    if pack.depth_reached < MIN_DEPTH:
        warnings.append("shallow")
    if len(pack.before_lines) > MAX_BEFORE_LINES or len(pack.after_lines) > MAX_AFTER_LINES:
        warnings.append("line_limit")
    mate_verified_any = False
    before_lines = []
    for index, line in enumerate(pack.before_lines[:MAX_BEFORE_LINES]):
        cleaned_line, mv = _verify_line(before, line, f"before_lines[{index}]", warnings)
        before_lines.append(cleaned_line)
        mate_verified_any = mate_verified_any or mv
    after_lines = []
    for index, line in enumerate(pack.after_lines[:MAX_AFTER_LINES]):
        cleaned_line, mv = _verify_line(after, line, f"after_lines[{index}]", warnings)
        after_lines.append(cleaned_line)
        mate_verified_any = mate_verified_any or mv
    threat = None
    if pack.threat:
        threat_line, _ = _verify_line(_board(pack.threat.fen), pack.threat.line, "threat", warnings)
        threat = Threat(pack.threat.fen, threat_line)
    best_line = list(before_lines[0].pv) if before_lines else []
    if not best_line:
        warnings.append("missing_best_move")
    root_eval = before_lines[0] if before_lines else None
    played_eval = after_lines[0] if after_lines else None
    eval_basis = "after_lines[0]"
    matching = next((line for line in before_lines if line.pv and line.pv[0] == pack.move_uci), None)
    after_primary = played_eval
    if matching and (played_eval is None or (root_eval and played_eval.depth < root_eval.depth - 2)):
        played_eval = matching
        eval_basis = f"before_lines[{before_lines.index(matching)}]"
    reply_line = list(played_eval.pv[1:] if eval_basis.startswith("before") else played_eval.pv) if played_eval else []
    if not reply_line and after_primary and after_primary.pv:
        # Preserve a verified after-move reply PV even when root matching line is 1-ply.
        reply_line = list(after_primary.pv)
    if not reply_line and not after.is_game_over():
        warnings.append("missing_reply_pv")
    cleaned = replace(pack, before_lines=before_lines, after_lines=after_lines, threat=threat)
    compensation = {}
    notes = []
    if root_eval:
        for label, moves, evaluation in (("played", [pack.move_uci, *reply_line], played_eval),
                                         ("best", best_line, root_eval)):
            if not moves or not evaluation:
                continue
            timeline = replay(before.fen(), moves, max_plies=len(moves))
            end = chess.Board(timeline.plies[timeline.quiet_end_index - 1].fen_after)
            for side in (chess.WHITE, chess.BLACK):
                change = material_balance(end, side) - material_balance(before, side)
                pre_ep = _line_points(root_eval, side, pack.player_rating)
                post_ep = _line_points(evaluation, side, pack.player_rating)
                if change <= -2 and pre_ep is not None and post_ep is not None and post_ep >= pre_ep - .05:
                    compensation[label] = "white" if side else "black"
                    notes.append("compensation")
            if evaluation.cp is None or evaluation.mate:
                continue
            balance = material_balance(end, chess.WHITE)
            favored = "white" if evaluation.cp > 0 else "black"
            if not end.is_checkmate() and balance * evaluation.cp < 0 and abs(balance - evaluation.cp / 100) > 3 and compensation.get(label) != favored:
                warnings.append("eval_conflict")
    warnings = list(dict.fromkeys(warnings))
    partial_markers = ("shallow", "missing_best_move", "mate_truncated", "mate_unverified", "illegal_pv")
    has_partial = any(any(w.startswith(prefix) for prefix in partial_markers) for w in warnings)
    evidence_status = "PARTIAL" if has_partial else "FULL"
    return VerifiedPack(
        pack=cleaned,
        played_line=[pack.move_uci, *reply_line],
        best_line=best_line,
        reply_line=reply_line,
        warnings=warnings,
        confidence=round(max(0.0, 1.0 - 0.1 * len(warnings)), 2),
        played_eval=played_eval,
        eval_basis=eval_basis,
        compensation=compensation,
        notes=list(dict.fromkeys(notes)),
        evidence_status=evidence_status,
        mate_verified=mate_verified_any,
    )
