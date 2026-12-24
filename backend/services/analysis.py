"""Canonical game-analysis and move-explanation service layer.

Consolidates score conversion, opening lookup, move classification, rate limiting,
and verified explanation orchestration so API routes stay thin and share one
authoritative reasoning path.
"""

from __future__ import annotations

from dataclasses import asdict
import logging
import time
from typing import Dict, List, Optional, Union
import uuid

import chess
from fastapi import HTTPException, status

from backend.config import EXPLAIN_MAX_PER_HOUR, MATE_EVAL_MAX
from backend.engine.opening_book import (
    classify_game_opening_sequence,
    lookup_opening,
)
from backend.engine.position_delta import extract_piece_movement
from backend.engine.position_parser import parse_fen, parse_pgn, pv_to_san
from backend.evidence.debug import build_debug, redact_debug
from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id
from backend.evidence.types import EvidencePack, Line, MotifEvidence
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_story, explain_story
from backend.explanation.llm_generator import get_explanation
from backend.inference.classifier import classify_with_loss, missed_opportunity
from backend.models import (
    AnalysisEvidenceSchema,
    ClientLine,
    ClientPositionEval,
    ConceptMatchSchema,
    ExplanationResponseSchema,
    GameAnalysisResponse,
    GameAnalysisSummarySchema,
    MoveAnalysisSchema,
    MoveExplanationItemSchema,
    PositionDeltaSchema,
    PositionEvalEvidenceSchema,
    StockfishResult,
)

logger = logging.getLogger(__name__)

_EXPLAIN_RATE_LIMIT: Dict[str, List[float]] = {}


def _mate_to_eval(mate_in: int) -> float:
    dist = min(99, abs(mate_in))
    sign = 1.0 if mate_in > 0 else -1.0
    return sign * (MATE_EVAL_MAX - dist)


def _line_to_eval(score_cp: Optional[int], mate_in: Optional[int]) -> float:
    if mate_in is not None and mate_in != 0:
        return _mate_to_eval(mate_in)
    return round((score_cp if score_cp is not None else 0) / 100.0, 2)


def position_eval_to_stockfish_result(
    pos: Optional[Union[PositionEvalEvidenceSchema, ClientPositionEval]],
    board: chess.Board,
) -> StockfishResult:
    """Canonical converter from either client evaluation schema to StockfishResult.

    Replaces the previously duplicated `evidence_eval_to_stockfish_result` and
    `client_eval_to_stockfish_result` functions.
    """
    if pos is None:
        if board.is_checkmate():
            eval_val = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
            mate_in: Optional[int] = 0
        else:
            eval_val = 0.0
            mate_in = None
        return StockfishResult(eval=eval_val, best_move="", pv=[], depth=0, mate_in=mate_in)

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

    if raw_mate is not None and raw_mate != 0:
        mate_in = raw_mate
        eval_val = _mate_to_eval(raw_mate)
    elif board.is_checkmate():
        mate_in = 0
        eval_val = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
    elif board.is_stalemate() or board.is_insufficient_material():
        mate_in = None
        eval_val = 0.0
    else:
        mate_in = None
        eval_val = round((raw_cp if raw_cp is not None else 0) / 100.0, 2)

    alt_evals: List[float] = []
    candidate_evals: Dict[str, float] = {}
    for line in alt_lines:
        if isinstance(line, PositionEvalEvidenceSchema):
            l_cp, l_mate, l_depth, l_uci = line.score_cp, line.mate_in, line.depth, line.best_move_uci
        else:
            l_cp, l_mate, l_depth = line.cp, line.mate, line.depth
            l_uci = line.pv[0] if line.pv else ""
        alt_val = _line_to_eval(l_cp, l_mate)
        if l_depth >= raw_depth - 1:
            alt_evals.append(alt_val)
        if l_uci:
            candidate_evals[l_uci] = alt_val

    if played_line and played_line.best_move_uci:
        if played_line.mate_in is not None and played_line.mate_in != 0:
            score: Optional[float] = _mate_to_eval(played_line.mate_in)
        elif played_line.score_cp is not None:
            score = played_line.score_cp / 100.0
        else:
            score = None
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
        depth=raw_depth,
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


def move_identity(before: chess.Board, move: chess.Move, after: chess.Board) -> PositionDeltaSchema:
    """Only movement facts needed for classification and the board UI."""
    return PositionDeltaSchema(
        move_uci=move.uci(),
        move_san=before.san(move),
        **extract_piece_movement(before, move, after),
        is_check=after.is_check(),
        is_checkmate=after.is_checkmate(),
        castling_rights_changed=before.castling_rights != after.castling_rights,
    )


def classify_client_move(
    fen_before: str,
    move_input: str,
    sf_before: Optional[StockfishResult] = None,
    sf_after: Optional[StockfishResult] = None,
    analysis_stage: int = 1,
    opening_name: Optional[str] = None,
    opening_book_hit: bool = False,
    book_moves: Optional[List[str]] = None,
    eval_source: str = "client",
    is_recapture: bool = False,
    player_level: Optional[str] = None,
    player_rating: Optional[int] = None,
    previous_move: Optional[MoveAnalysisSchema] = None,
) -> MoveAnalysisSchema:
    """Classify a submitted move without generating coaching text."""
    try:
        board_before = parse_fen(fen_before)
        move = board_before.parse_san(move_input)
        if move not in board_before.legal_moves:
            raise ValueError("Illegal move")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid position or move: {exc}") from exc
    board_after = board_before.copy(stack=False)
    board_after.push(move)
    delta = move_identity(board_before, move, board_after)
    sf_before = sf_before or position_eval_to_stockfish_result(None, board_before)
    sf_after = sf_after or position_eval_to_stockfish_result(None, board_after)
    white = board_before.turn == chess.WHITE
    classification, _, ep_loss = classify_with_loss(
        delta,
        sf_before,
        sf_after,
        fen_before=fen_before,
        is_recapture=is_recapture,
        player_rating=player_rating,
        player_level=player_level or "intermediate",
        opening_book_hit=opening_book_hit,
    )
    if previous_move and missed_opportunity(
        classification, sf_before.eval, sf_after.eval, ep_loss, previous_move.ep_loss, white, player_rating
    ):
        classification = "MISS"
    return MoveAnalysisSchema(
        move_san=delta.move_san,
        move_uci=delta.move_uci,
        classification=classification,
        eval_before=sf_before.eval,
        eval_after=sf_after.eval,
        eval_delta=(sf_after.eval - sf_before.eval) * (1 if white else -1),
        best_move=sf_before.best_move,
        best_move_explanation="",
        continuation=sf_before.pv,
        continuation_san=pv_to_san(fen_before, sf_before.pv, max_moves=8) if sf_before.pv else "",
        position_delta=delta,
        concepts_matched=[],
        reasoning_chain=[],
        explanation="",
        lesson="",
        explanation_source="",
        analysis_stage=analysis_stage,
        analysis_depth=min(sf_before.depth, sf_after.depth) if sf_before.depth and sf_after.depth else 0,
        opening_name=opening_name,
        opening_book_hit=opening_book_hit,
        book_moves=book_moves or [],
        eval_source=eval_source,
        ep_loss=round(ep_loss, 4),
    )


def generate_game_summary(
    moves: List[MoveAnalysisSchema],
    opening_name: Optional[str] = None,
    opening_eco: Optional[str] = None,
) -> GameAnalysisSummarySchema:
    """Aggregates move grades and opening information."""
    total_blunders = sum(1 for m in moves if m.classification == "BLUNDER")
    total_mistakes = sum(1 for m in moves if m.classification == "MISTAKE")
    total_inaccuracies = sum(1 for m in moves if m.classification == "INACCURACY")

    key_moments = (
        sorted(
            [m for m in moves if not m.opening_book_hit],
            key=lambda m: abs(m.eval_delta),
            reverse=True,
        )[:3]
        if moves
        else []
    )

    return GameAnalysisSummarySchema(
        total_blunders=total_blunders,
        total_mistakes=total_mistakes,
        total_inaccuracies=total_inaccuracies,
        key_moments=key_moments,
        recurring_weaknesses=[],
        opening_name=opening_name,
        opening_eco=opening_eco,
    )


def analyze_game_with_evals(
    pgn: str,
    positions: Optional[List[ClientPositionEval]] = None,
    player_level: Optional[str] = None,
) -> GameAnalysisResponse:
    if not positions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Client engine evaluations required. Raw PGN analysis without evaluations is not supported.",
        )
    try:
        moves_data = parse_pgn(pgn)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid PGN text: {ve}",
        ) from ve

    if not moves_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The provided PGN contains no valid moves.",
        )

    expected_fens = [moves_data[0]["fen_before"]] + [m["fen_after"] for m in moves_data]
    n_expected = len(expected_fens)

    if len(positions) != n_expected:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"positions length mismatch: {len(positions)} != expected {n_expected}",
        )
    for i in range(n_expected):
        try:
            expected_board = chess.Board(expected_fens[i])
            client_board = chess.Board(positions[i].fen)
            if client_board.epd() != expected_board.epd():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"position mismatch at {i}",
                )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"position mismatch at {i}",
            ) from exc

    uci_moves = [m["uci"] for m in moves_data]
    opening_classifications = classify_game_opening_sequence(uci_moves)
    game_opening_name: Optional[str] = None
    game_opening_eco: Optional[str] = None

    for oc in opening_classifications:
        if oc.opening_name:
            game_opening_name = oc.opening_name
        if oc.eco:
            game_opening_eco = oc.eco

    results: List[StockfishResult] = [
        position_eval_to_stockfish_result(positions[i], chess.Board(fen))
        for i, fen in enumerate(expected_fens)
    ]

    final_moves: List[MoveAnalysisSchema] = []
    for i, move_info in enumerate(moves_data):
        oc = opening_classifications[i] if i < len(opening_classifications) else None
        is_book = oc.is_book if oc else False
        op_name = oc.opening_name if oc else None
        book_moves = oc.book_continuations if oc else []
        stage = 2 if positions[i].stage == 2 and positions[i + 1].stage == 2 else 1

        is_recap = False
        if i > 0 and move_info.get("fen_before"):
            try:
                b_prev = chess.Board(moves_data[i - 1]["fen_before"])
                prev_mv = chess.Move.from_uci(moves_data[i - 1]["uci"])
                b_curr = chess.Board(move_info["fen_before"])
                curr_mv = chess.Move.from_uci(move_info["uci"])
                if b_prev.is_capture(prev_mv) and b_curr.is_capture(curr_mv):
                    if prev_mv.to_square == curr_mv.to_square:
                        is_recap = True
            except Exception:
                is_recap = False

        final_moves.append(
            classify_client_move(
                fen_before=move_info["fen_before"],
                move_input=move_info["san"],
                sf_before=results[i],
                sf_after=results[i + 1],
                analysis_stage=stage,
                eval_source="client",
                opening_name=op_name,
                opening_book_hit=is_book,
                book_moves=book_moves,
                is_recapture=is_recap,
                player_level=player_level,
                previous_move=final_moves[-1] if final_moves else None,
            )
        )

    summary = generate_game_summary(
        final_moves,
        opening_name=game_opening_name,
        opening_eco=game_opening_eco,
    )

    return GameAnalysisResponse(
        game_id=uuid.uuid4().hex[:8],
        moves=final_moves,
        summary=summary,
        opening_name=game_opening_name,
        opening_eco=game_opening_eco,
    )


def analyze_game_evidence_service(evidence: AnalysisEvidenceSchema) -> ExplanationResponseSchema:
    """Analyzes a complete game using structured client engine evidence."""
    if not evidence.moves:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Evidence must contain at least one move.",
        )

    uci_moves = [m.uci for m in evidence.moves]
    opening_classifications = classify_game_opening_sequence(uci_moves)
    game_opening_name: Optional[str] = None
    game_opening_eco: Optional[str] = None

    for oc in opening_classifications:
        if oc.opening_name:
            game_opening_name = oc.opening_name
        if oc.eco:
            game_opening_eco = oc.eco

    if evidence.game_metadata:
        if not game_opening_name and evidence.game_metadata.get("opening_name"):
            game_opening_name = evidence.game_metadata["opening_name"]
        if not game_opening_eco and evidence.game_metadata.get("opening_eco"):
            game_opening_eco = evidence.game_metadata["opening_eco"]

    analysis_items: List[MoveExplanationItemSchema] = []
    moves_for_summary: List[MoveAnalysisSchema] = []

    for i, m in enumerate(evidence.moves):
        try:
            board_b = parse_fen(m.fen_before)
        except ValueError as ve:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid FEN before at move index {i}: {ve}",
            ) from ve

        try:
            move_obj = chess.Move.from_uci(m.uci)
            if move_obj not in board_b.legal_moves:
                move_obj = board_b.parse_san(m.san)
        except Exception:
            try:
                move_obj = board_b.parse_san(m.san)
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Illegal move '{m.san}' at move index {i}: {exc}",
                ) from exc

        board_a = board_b.copy()
        board_a.push(move_obj)
        try:
            expected_a = parse_fen(m.fen_after)
            if board_a.epd() != expected_a.epd():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"FEN after mismatch at move index {i}",
                )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid FEN after at move index {i}",
            ) from exc

        sf_before = position_eval_to_stockfish_result(m.eval_before, board_b)
        sf_after = position_eval_to_stockfish_result(m.eval_after, board_a)

        oc = opening_classifications[i] if i < len(opening_classifications) else None
        is_book = oc.is_book if oc else False
        op_name = oc.opening_name if oc else None
        book_moves: List[str] = oc.book_continuations if oc else []

        is_recap = False
        if i > 0:
            try:
                prev_m = evidence.moves[i - 1]
                b_prev = parse_fen(prev_m.fen_before)
                mv_prev = chess.Move.from_uci(prev_m.uci)
                if b_prev.is_capture(mv_prev) and board_b.is_capture(move_obj):
                    if mv_prev.to_square == move_obj.to_square:
                        is_recap = True
            except Exception:
                is_recap = False

        moves_for_summary.append(
            classify_client_move(
                fen_before=m.fen_before,
                move_input=m.san,
                sf_before=sf_before,
                sf_after=sf_after,
                analysis_stage=m.stage,
                eval_source="client",
                opening_name=op_name,
                opening_book_hit=is_book,
                book_moves=book_moves,
                is_recapture=is_recap,
                player_rating=m.player_rating,
                previous_move=moves_for_summary[-1] if moves_for_summary else None,
            )
        )

    for m, res in zip(evidence.moves, moves_for_summary):
        best_uci = m.eval_before.best_move_uci or (m.eval_before.pv[0] if m.eval_before.pv else "")
        analysis_items.append(
            MoveExplanationItemSchema(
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
        )

    summary = generate_game_summary(
        moves_for_summary,
        opening_name=game_opening_name,
        opening_eco=game_opening_eco,
    )

    return ExplanationResponseSchema(
        schema_version="1.0",
        game_id=uuid.uuid4().hex[:8],
        summary=summary,
        moves=analysis_items,
        opening_name=game_opening_name,
        opening_eco=game_opening_eco,
    )


def check_explanation_rate_limit(client_ip: str, *, max_per_hour: int | None = None) -> bool:
    """In-memory per-IP hourly rate limiter for LLM explanation requests."""
    limit = EXPLAIN_MAX_PER_HOUR if max_per_hour is None else max_per_hour
    now = time.time()
    history = [ts for ts in _EXPLAIN_RATE_LIMIT.get(client_ip, []) if ts > now - 3600]
    limited = len(history) >= limit
    if not limited:
        history.append(now)
    _EXPLAIN_RATE_LIMIT[client_ip] = history
    return limited


def explain_verified(
    pack: EvidencePack,
    *,
    stage: int,
    rate_limited: bool,
    api_key: str | None,
    user_provider: str | None,
    classification_override: str | None,
    index: int | None = None,
    debug: bool = False,
    provider=None,
) -> MoveAnalysisSchema:
    """Single verified explanation pipeline shared by all explanation routes."""
    verified = verify_pack(pack)
    pack = verified.pack
    before = chess.Board(pack.fen_before)
    move = chess.Move.from_uci(pack.move_uci)
    san = before.san(move)
    after = before.copy(stack=False)
    after.push(move)

    sf_before = verified_lines_to_stockfish_result(before, pack.before_lines, pack.depth_reached)
    sf_after = verified_lines_to_stockfish_result(after, pack.after_lines, pack.depth_reached)
    delta = move_identity(before, move, after)

    opening_name = None
    book_moves: List[str] = []
    is_book = False
    if pack.history_uci or index == 0:
        sequence = classify_game_opening_sequence([*pack.history_uci, pack.move_uci])
        if sequence:
            entry = sequence[-1]
            opening_name, book_moves, is_book = entry.opening_name, entry.book_continuations, entry.is_book
    else:
        entry = lookup_opening(pack.fen_before)
        if entry:
            opening_name, book_moves = entry.name, entry.moves
            is_book = san in book_moves or pack.move_uci in book_moves

    trace = build_debug(verified) if debug else None
    story = build_story(verified, opening_book_hit=is_book, opening_name=opening_name, trace=trace)

    # `classification_override` is NEVER authoritative — diagnostic comparison only.
    if classification_override and classification_override.upper() != story.classification:
        verified.warnings.append("classification_mismatch")
        story.notes.append("classification_mismatch")
    if trace is not None:
        trace["classification"] = {
            "frontend": classification_override,
            "backend": story.classification,
            "ep_loss": story.ep_loss,
            "evidence_status": verified.evidence_status,
        }
        trace["story"] = asdict(story)

    explanation, source = explain_story(
        story,
        pack.player_level,
        use_llm=not rate_limited,
        user_api_key=api_key,
        user_provider=user_provider,
        provider=provider or get_explanation,
        trace=trace,
    )
    findings = [item for item in [story.main, *story.support] if item is not None]
    concepts = [
        ConceptMatchSchema(
            concept_id=finding_id(item),
            confidence="high" if isinstance(item, MotifEvidence) else "medium",
            evidence=[item.fact],
        )
        for item in findings
    ]
    best_reason = compose_from_story(story.best_move_story)["because"] if story.best_move_story else ""

    return MoveAnalysisSchema(
        move_san=san,
        move_uci=pack.move_uci,
        classification=story.classification,
        eval_before=sf_before.eval,
        eval_after=sf_after.eval,
        eval_delta=(sf_after.eval - sf_before.eval) * (1 if before.turn else -1),
        best_move=sf_before.best_move,
        best_move_explanation=best_reason,
        continuation=verified.best_line,
        continuation_san=pv_to_san(pack.fen_before, verified.best_line, max_moves=12),
        position_delta=delta,
        concepts_matched=concepts,
        reasoning_chain=[item.fact for item in findings],
        explanation=explanation["because"],
        lesson=explanation["lesson"],
        explanation_source=source,
        headline=explanation["headline"],
        because=explanation["because"],
        line=explanation["line"],
        story_type=story.type,
        confidence=story.confidence,
        warnings=verified.warnings,
        debug=redact_debug(trace, api_key) if trace is not None else None,
        rate_limited=rate_limited,
        analysis_stage=stage,
        analysis_depth=pack.depth_reached,
        analysis_degraded=bool(verified.warnings),
        opening_name=opening_name,
        opening_book_hit=is_book,
        book_moves=book_moves,
        eval_source="client",
        ep_loss=story.ep_loss,
    )
