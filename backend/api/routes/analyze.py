"""Thin HTTP routes for client-evaluation classification and verified chess explanations.

All orchestration, score conversion, classification, and explanation logic lives
in `backend.services.analysis`.
"""

from __future__ import annotations

from typing import List

import chess
from fastapi import APIRouter, HTTPException, Request, status

from backend.engine.opening_book import classify_game_opening_sequence, lookup_opening
from backend.engine.position_parser import parse_fen
from backend.evidence.adapter import from_legacy_request, from_move_evidence
from backend.models import (
    AnalysisEvidenceSchema,
    AnalyzeGameEvalsRequest,
    AnalyzeGameRequest,
    ExplainEvidenceRequest,
    ExplainMoveRequest,
    ExplanationResponseSchema,
    GameAnalysisResponse,
    MoveAnalysisEvidenceRequest,
    MoveAnalysisSchema,
    MoveExplanationItemSchema,
)
from backend.config import EXPLAIN_MAX_PER_HOUR
from backend.explanation.compose import _cache as _EXPLAIN_CACHE
from backend.explanation.llm_generator import get_explanation
from backend.services.analysis import (
    _EXPLAIN_RATE_LIMIT,
    analyze_game_evidence_service,
    analyze_game_with_evals,
    check_explanation_rate_limit,
    classify_client_move,
    explain_verified as _explain_verified,
    generate_game_summary,
    position_eval_to_stockfish_result,
)

# Re-exported for compatibility with existing test suites and diagnostics.
__all__ = [
    "router",
    "_EXPLAIN_CACHE",
    "_EXPLAIN_RATE_LIMIT",
    "_explain_verified",
    "classify_client_move",
    "generate_game_summary",
    "get_explanation",
    "position_eval_to_stockfish_result",
]

router = APIRouter(prefix="/analyze", tags=["analyze"])


def _client_ip(raw_req: Request) -> str:
    return (
        raw_req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (raw_req.client.host if raw_req.client else "unknown")
    )


@router.post("/game/evals", response_model=GameAnalysisResponse)
def analyze_game_with_client_evals(request: AnalyzeGameEvalsRequest) -> GameAnalysisResponse:
    """Analyzes a game using full sequence of evaluations computed by client browser engine."""
    if len(request.positions) > 800:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="positions list exceeds max limit of 800",
        )
    return analyze_game_with_evals(request.pgn, request.positions)


@router.post("/game", response_model=GameAnalysisResponse)
def analyze_game(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Analyzes a complete chess game. Requires client-provided evaluations."""
    return analyze_game_with_evals(request.pgn, request.positions)


@router.post("/explain", response_model=MoveAnalysisSchema)
def explain_move(request: ExplainMoveRequest, raw_req: Request) -> MoveAnalysisSchema:
    """Compatibility endpoint routing legacy requests through the canonical verified pipeline."""
    try:
        pack = from_legacy_request(request)
        return _explain_verified(
            pack,
            stage=request.analysis_stage,
            rate_limited=check_explanation_rate_limit(_client_ip(raw_req), max_per_hour=EXPLAIN_MAX_PER_HOUR),
            api_key=request.api_key,
            user_provider=request.user_provider,
            classification_override=request.classification_override,
            debug=request.debug,
            provider=get_explanation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/evidence/game", response_model=ExplanationResponseSchema)
def analyze_game_evidence(evidence: AnalysisEvidenceSchema) -> ExplanationResponseSchema:
    """Analyzes a complete game using structured client engine evidence report."""
    return analyze_game_evidence_service(evidence)


@router.post("/evidence/move", response_model=MoveExplanationItemSchema)
def analyze_move_evidence(request: MoveAnalysisEvidenceRequest) -> MoveExplanationItemSchema:
    """Analyzes a single move from structured client evidence."""
    m = request.move_evidence
    try:
        board_b = parse_fen(m.fen_before)
        move_obj = chess.Move.from_uci(m.uci)
        if move_obj not in board_b.legal_moves:
            move_obj = board_b.parse_san(m.san)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Illegal move '{m.san}': {exc}",
        ) from exc

    board_a = board_b.copy()
    board_a.push(move_obj)
    try:
        if board_a.epd() != parse_fen(m.fen_after).epd():
            raise ValueError("position mismatch")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="FEN after mismatch") from exc

    sf_before = position_eval_to_stockfish_result(m.eval_before, board_b)
    sf_after = position_eval_to_stockfish_result(m.eval_after, board_a)

    is_book = False
    op_name = None
    book_moves: List[str] = []

    if m.history_uci is not None:
        op_seq = classify_game_opening_sequence([*m.history_uci, m.uci])
        if op_seq:
            curr_op = op_seq[-1]
            is_book, op_name, book_moves = curr_op.is_book, curr_op.opening_name, curr_op.book_continuations
    elif m.index == 0:
        op_seq = classify_game_opening_sequence([m.uci])
        if op_seq:
            curr_op = op_seq[-1]
            is_book, op_name, book_moves = curr_op.is_book, curr_op.opening_name, curr_op.book_continuations
    else:
        book_entry = lookup_opening(m.fen_before)
        if book_entry:
            op_name, book_moves = book_entry.name, book_entry.moves
            if m.san in book_entry.moves or m.uci in book_entry.moves:
                is_book = True

    res = classify_client_move(
        fen_before=m.fen_before,
        move_input=m.san,
        sf_before=sf_before,
        sf_after=sf_after,
        analysis_stage=m.stage,
        eval_source="client",
        opening_name=op_name,
        opening_book_hit=is_book,
        book_moves=book_moves,
        player_rating=m.player_rating,
        player_level=request.player_level,
    )

    best_uci = m.eval_before.best_move_uci or (m.eval_before.pv[0] if m.eval_before.pv else "")
    return MoveExplanationItemSchema(
        index=m.index,
        san=res.move_san,
        uci=res.move_uci,
        fen_before=m.fen_before,
        fen_after=m.fen_after,
        classification=res.classification,
        classification_reason=res.best_move_explanation,
        eval_before=res.eval_before,
        eval_after=res.eval_after,
        eval_delta=res.eval_delta,
        ep_loss=res.ep_loss,
        best_move=res.best_move,
        best_move_uci=best_uci,
        continuation_san=res.continuation_san,
        position_delta=res.position_delta,
        concepts_matched=res.concepts_matched,
        reasoning_chain=res.reasoning_chain,
        explanation=res.explanation,
        lesson=res.lesson,
        explanation_source=res.explanation_source,
        rate_limited=res.rate_limited,
    )


@router.post("/evidence/explain", response_model=MoveExplanationItemSchema)
def explain_move_evidence(request: ExplainEvidenceRequest, raw_req: Request) -> MoveExplanationItemSchema:
    """Explain verified client evidence, retaining the existing response contract."""
    m = request.move_evidence
    try:
        pack = from_move_evidence(m, request.player_level)
        res = _explain_verified(
            pack,
            stage=m.stage,
            rate_limited=check_explanation_rate_limit(_client_ip(raw_req), max_per_hour=EXPLAIN_MAX_PER_HOUR),
            api_key=request.api_key,
            user_provider=request.user_provider,
            classification_override=request.classification_override,
            index=m.index,
            debug=request.debug,
            provider=get_explanation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MoveExplanationItemSchema(
        index=m.index,
        san=res.move_san,
        uci=res.move_uci,
        fen_before=m.fen_before,
        fen_after=m.fen_after,
        classification=res.classification,
        classification_reason=res.best_move_explanation,
        eval_before=res.eval_before,
        eval_after=res.eval_after,
        eval_delta=res.eval_delta,
        ep_loss=res.ep_loss,
        best_move=res.best_move,
        best_move_uci=res.continuation[0] if res.continuation else "",
        continuation_san=res.continuation_san,
        position_delta=res.position_delta,
        concepts_matched=res.concepts_matched,
        reasoning_chain=res.reasoning_chain,
        explanation=res.explanation,
        lesson=res.lesson,
        explanation_source=res.explanation_source,
        rate_limited=res.rate_limited,
        headline=res.headline,
        because=res.because,
        line=res.line,
        story_type=res.story_type,
        confidence=res.confidence,
        warnings=res.warnings,
        debug=res.debug,
    )
