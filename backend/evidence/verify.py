"""Verify supplied positions and continuations using chess rules."""

from dataclasses import replace

import chess

from backend.evidence.config import (
    MAX_AFTER_LINES, MAX_BEFORE_LINES, MAX_CP, MAX_PV_PLIES, MIN_DEPTH,
)
from backend.evidence.types import EvidencePack, Line, Threat, VerifiedPack
from backend.evidence.timeline import material_balance


def _board(fen: str) -> chess.Board:
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise ValueError("Invalid FEN") from exc
    if not board.is_valid():
        raise ValueError("Invalid FEN position")
    return board


def _verify_line(root: chess.Board, line: Line, location: str, warnings: list[str]) -> Line:
    board = root.copy(stack=False)
    valid_pv: list[str] = []
    material_by_ply: list[int] = [material_balance(board, chess.WHITE)]
    last_capture = 0
    mate_ply = 0 if board.is_checkmate() else None
    if len(line.pv) > MAX_PV_PLIES:
        warnings.append(f"pv_limit:{location}")
    for uci in line.pv[:MAX_PV_PLIES]:
        try:
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                raise ValueError("Illegal PV move")
        except ValueError:
            warnings.append(f"illegal_pv:{location}:{len(valid_pv)}")
            break
        if board.is_capture(move):
            last_capture = len(valid_pv) + 1
        board.push(move)
        valid_pv.append(uci)
        material_by_ply.append(material_balance(board, chess.WHITE))
        if board.is_checkmate():
            mate_ply = len(valid_pv)

    cp = None if line.cp is None else max(-MAX_CP, min(MAX_CP, line.cp))
    if cp != line.cp:
        warnings.append(f"cp_clamped:{location}")
    mate = line.mate
    if mate is not None:
        if mate == 0:
            valid_mate = mate_ply == 0
        else:
            valid_mate = (
                mate_ply is not None and 0 < mate_ply <= 2 * abs(mate) - 1
                and board.turn != (mate > 0)
            )
        if not valid_mate:
            mate = None
            warnings.append(f"mate_unverified:{location}")

    quiet_end = last_capture or min(2, len(valid_pv))
    balance = material_by_ply[quiet_end]
    if mate_ply is None and cp is not None and balance * cp < 0 and abs(balance - cp / 100) > 3:
        warnings.append("eval_conflict")
    if line.depth < MIN_DEPTH:
        warnings.append("shallow")
    return replace(line, cp=cp, mate=mate, pv=valid_pv)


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
    before_lines = [
        _verify_line(before, line, f"before_lines[{index}]", warnings)
        for index, line in enumerate(pack.before_lines[:MAX_BEFORE_LINES])
    ]
    after_lines = [
        _verify_line(after, line, f"after_lines[{index}]", warnings)
        for index, line in enumerate(pack.after_lines[:MAX_AFTER_LINES])
    ]
    threat = None
    if pack.threat:
        threat = Threat(
            pack.threat.fen,
            _verify_line(_board(pack.threat.fen), pack.threat.line, "threat", warnings),
        )
    best_line = list(before_lines[0].pv) if before_lines else []
    if not best_line:
        warnings.append("missing_best_move")
    reply_line = list(after_lines[0].pv) if after_lines else []
    cleaned = replace(pack, before_lines=before_lines, after_lines=after_lines, threat=threat)
    warnings = list(dict.fromkeys(warnings))
    return VerifiedPack(
        pack=cleaned,
        played_line=[pack.move_uci, *reply_line],
        best_line=best_line,
        reply_line=reply_line,
        warnings=warnings,
        confidence=round(max(0.0, 1.0 - 0.1 * len(warnings)), 2),
    )
