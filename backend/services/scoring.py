"""Canonical White-centric score normalization and conversion helpers.

Replaces scattered score coalescing with explicit CP / MATE / TERMINAL / UNKNOWN
semantics so missing evaluations never silently become 0.0.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Union

import chess

from backend.config import MATE_EVAL_MAX
from backend.evidence.types import Line, NormalizedScore
from backend.models import (
    ClientLine,
    ClientPositionEval,
    EngineCandidateLineSchema,
    PositionEvalEvidenceSchema,
    StockfishResult,
)


def mate_to_eval(mate_in: int) -> float:
    """Convert signed mate distance to bounded display/legacy pawn sentinel."""
    dist = min(99, abs(mate_in))
    sign = 1.0 if mate_in > 0 else -1.0
    return sign * (MATE_EVAL_MAX - dist)


def normalize_score_fields(
    score_cp: Optional[int],
    mate_in: Optional[int],
    board: chess.Board,
    *,
    depth: int = 0,
    source: str = "client",
    mate_verified: bool = False,
    pv_complete: bool = True,
) -> NormalizedScore:
    """Normalize raw engine fields into an explicit White-centric NormalizedScore."""
    if board.is_checkmate():
        terminal = "checkmate_black" if board.turn == chess.WHITE else "checkmate_white"
        return NormalizedScore(
            kind="TERMINAL",
            mate=0,
            terminal=terminal,
            depth=depth,
            source=source,
            pv_complete=True,
            proof_status="VERIFIED",
        )
    if board.is_stalemate() or board.is_insufficient_material():
        return NormalizedScore(
            kind="TERMINAL",
            cp=0,
            terminal="draw",
            depth=depth,
            source=source,
            pv_complete=True,
            proof_status="VERIFIED",
        )
    if mate_in is not None and mate_in != 0:
        status = "VERIFIED" if mate_verified else ("TRUNCATED" if not pv_complete else "REPORTED")
        return NormalizedScore(
            kind="MATE",
            mate=mate_in,
            depth=depth,
            source=source,
            pv_complete=pv_complete,
            proof_status=status,
        )
    if score_cp is not None:
        return NormalizedScore(
            kind="CP",
            cp=score_cp,
            depth=depth,
            source=source,
            pv_complete=pv_complete,
            proof_status="VERIFIED" if pv_complete else "TRUNCATED",
        )
    return NormalizedScore(
        kind="UNKNOWN",
        depth=depth,
        source=source,
        pv_complete=False,
        proof_status="MISSING",
    )


def normalize_line_score(line: Optional[Line], board: chess.Board) -> NormalizedScore:
    """Normalize an internal verified `Line` against its root board."""
    if line is None:
        return normalize_score_fields(None, None, board, depth=0, source="missing", pv_complete=False)
    return normalize_score_fields(
        line.cp,
        line.mate,
        board,
        depth=line.depth,
        source="client",
        mate_verified=line.mate_verified,
        pv_complete=line.pv_complete,
    )


def normalized_score_to_eval(score: NormalizedScore) -> Optional[float]:
    """Convert a NormalizedScore to a legacy pawn float, preserving None for UNKNOWN."""
    if score.kind == "TERMINAL":
        if score.terminal == "checkmate_white":
            return MATE_EVAL_MAX
        if score.terminal == "checkmate_black":
            return -MATE_EVAL_MAX
        return 0.0
    if score.kind == "MATE" and score.mate is not None:
        return mate_to_eval(score.mate)
    if score.kind == "CP" and score.cp is not None:
        return round(score.cp / 100.0, 2)
    return None


def _line_to_eval_optional(score_cp: Optional[int], mate_in: Optional[int]) -> Optional[float]:
    if mate_in is not None and mate_in != 0:
        return mate_to_eval(mate_in)
    if score_cp is not None:
        return round(score_cp / 100.0, 2)
    return None


def position_eval_to_stockfish_result(
    pos: Optional[Union[PositionEvalEvidenceSchema, ClientPositionEval]],
    board: chess.Board,
) -> StockfishResult:
    """Canonical converter from either client evaluation schema to StockfishResult.

    Missing non-terminal scores produce `depth=0` and keep `eval=0.0` ONLY at the
    legacy StockfishResult boundary where the field is typed `float`; callers
    needing strict unknown-eval distinction should use `normalize_score_fields`.
    """
    if pos is None:
        norm = normalize_score_fields(None, None, board, depth=0, source="missing", pv_complete=False)
        eval_val = normalized_score_to_eval(norm)
        return StockfishResult(
            eval=eval_val if eval_val is not None else 0.0,
            best_move="",
            pv=[],
            depth=0,
            mate_in=norm.mate,
        )

    if isinstance(pos, PositionEvalEvidenceSchema):
        raw_best = pos.best_move_uci or ""
        raw_san = pos.best_move_san or ""
        raw_cp = pos.score_cp
        raw_mate = pos.mate_in
        raw_pv = list(pos.pv)
        raw_depth = pos.depth
        alt_lines = pos.alt_lines or []
        played_line = pos.played_line
    else:
        raw_best = pos.best_move or ""
        raw_san = ""
        raw_cp = pos.cp
        raw_mate = pos.mate
        raw_pv = list(pos.pv)
        raw_depth = pos.depth
        alt_lines = pos.lines[1:] if pos.lines and len(pos.lines) > 1 else []
        played_line = None

    best_uci = raw_best.strip()
    if not best_uci and raw_pv:
        best_uci = raw_pv[0].strip()

    best_move_san = raw_san
    if not best_move_san and best_uci:
        try:
            best_move_san = board.san(chess.Move.from_uci(best_uci))
        except Exception:
            best_move_san = best_uci

    norm = normalize_score_fields(raw_cp, raw_mate, board, depth=raw_depth, source="client")
    eval_opt = normalized_score_to_eval(norm)
    eval_val = eval_opt if eval_opt is not None else 0.0
    mate_in = norm.mate if norm.kind in ("MATE", "TERMINAL") else None

    alt_evals: List[float] = []
    candidate_evals: Dict[str, float] = {}
    for line in alt_lines:
        if isinstance(line, (PositionEvalEvidenceSchema, EngineCandidateLineSchema)):
            l_cp, l_mate, l_depth, l_uci = line.score_cp, line.mate_in, line.depth, line.best_move_uci
        else:
            l_cp, l_mate, l_depth = line.cp, line.mate, line.depth
            l_uci = line.pv[0] if line.pv else ""
        alt_val = _line_to_eval_optional(l_cp, l_mate)
        if alt_val is None:
            continue
        if l_depth >= raw_depth - 1:
            alt_evals.append(alt_val)
        if l_uci:
            candidate_evals[l_uci] = alt_val

    if played_line and played_line.best_move_uci:
        score = _line_to_eval_optional(played_line.score_cp, played_line.mate_in)
        if score is not None:
            try:
                candidate = chess.Move.from_uci(played_line.best_move_uci)
                if candidate in board.legal_moves:
                    candidate_evals[played_line.best_move_uci] = score
            except ValueError:
                pass

    return StockfishResult(
        eval=eval_val,
        best_move=best_move_san,
        pv=raw_pv,
        depth=raw_depth if norm.kind != "UNKNOWN" else 0,
        mate_in=mate_in,
        alt_evals=alt_evals,
        candidate_evals=candidate_evals,
    )


def verified_lines_to_stockfish_result(
    board: chess.Board,
    lines: List[Line],
    depth: int,
) -> StockfishResult:
    """Convert verified internal `Line` objects to StockfishResult via canonical path."""
    if not lines:
        return position_eval_to_stockfish_result(None, board)
    primary = lines[0]
    position = ClientPositionEval(
        fen=board.fen(),
        cp=primary.cp,
        mate=primary.mate,
        depth=min(depth, primary.depth),
        pv=primary.pv,
        lines=[
            ClientLine(multipv=index + 1, cp=line.cp, mate=line.mate, depth=line.depth, pv=line.pv)
            for index, line in enumerate(lines)
        ],
    )
    return position_eval_to_stockfish_result(position, board)
