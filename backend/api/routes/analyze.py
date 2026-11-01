"""Analysis endpoints for single move and full game chess inference.

Layer: Layer 5 — API Layer
Responsibility: Accepts PGN/FEN requests, coordinates opening book fast-path,
lightweight in-process engine fast preview, two-stage selective deep Stockfish analysis across layers 1-4,
and returns structured MoveAnalysis / GameAnalysis responses.
"""

from collections import Counter
from dataclasses import asdict
import gc
import json
import logging
import os
import time
import uuid
from typing import Any, Dict, Iterator, List, Optional
from unittest.mock import Mock

import chess
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

from backend.config import (
    DEEP_ANALYSIS_DEPTH,
    DEEP_ANALYSIS_MULTIPV,
    DEEP_ANALYSIS_TIME_LIMIT,
    DEFAULT_MOVE_TIME_LIMIT,
    EXPLAIN_MAX_PER_HOUR,
    LICHESS_ENABLED,
    SCREENING_DEPTH,
    SCREENING_MULTIPV,
    SCREENING_TIME_LIMIT,
    STOCKFISH_DEPTH,
    STOCKFISH_MULTIPV,
)
from backend.engine.lichess_client import get_cloud_eval, pv_to_san
from backend.engine.lightweight_engine import analyze_lightweight
from backend.engine.opening_book import OpeningBookEntry, lookup_opening
from backend.engine.position_delta import compute_position_delta
from backend.engine.position_parser import apply_move, parse_fen, parse_pgn
from backend.engine.stockfish_client import StockfishSession, analyze
from backend.explanation.llm_generator import build_llm_prompt, get_explanation
from backend.explanation.template_generator import generate_explanation
from backend.inference.candidate_selector import select_deep_analysis_candidates
from backend.inference.causal_chain import build_reasoning_chain
from backend.inference.classifier import classify_move, get_best_move_explanation
from backend.inference.concept_matcher import match_concepts
from backend.models import (
    AnalyzeGameRequest,
    AnalyzeMoveRequest,
    ConceptMatchSchema,
    ExplainMoveRequest,
    GameAnalysisResponse,
    GameAnalysisSummarySchema,
    MoveAnalysisSchema,
    PositionDeltaSchema,
    StockfishResult,
)

router = APIRouter(prefix="/analyze", tags=["analyze"])

_EXPLAIN_RATE_LIMIT: Dict[str, List[float]] = {}
_EXPLAIN_CACHE: Dict[tuple, MoveAnalysisSchema] = {}


def execute_move_analysis_pipeline(
    fen_before: str,
    move_input: str,
    player_level: str = "intermediate",
    use_llm: bool = False,
    api_key: Optional[str] = None,
    user_provider: Optional[str] = "gemini",
    depth: int = STOCKFISH_DEPTH,
    multipv: int = STOCKFISH_MULTIPV,
    time_limit: float = DEFAULT_MOVE_TIME_LIMIT,
    session: Optional[StockfishSession] = None,
    sf_before: Optional[StockfishResult] = None,
    sf_after: Optional[StockfishResult] = None,
    analysis_stage: int = 1,
    opening_name: Optional[str] = None,
    opening_book_hit: bool = False,
    book_moves: Optional[List[str]] = None,
    use_lightweight_engine: bool = False,
    eval_source: str = "stockfish",
    llm_for_book: bool = False,
) -> MoveAnalysisSchema:
    """Executes the full 4-layer inferential engine analysis pipeline for a single move."""
    # 1. Validate FEN and Parse board
    try:
        board_before = parse_fen(fen_before)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid FEN position: {ve}",
        ) from ve

    # 2. Resolve move object and validate legality
    try:
        try:
            move_obj = chess.Move.from_uci(move_input)
            if move_obj not in board_before.legal_moves:
                move_obj = board_before.parse_san(move_input)
        except Exception:
            move_obj = board_before.parse_san(move_input)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Illegal or invalid move '{move_input}': {exc}",
        ) from exc

    if move_obj not in board_before.legal_moves:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Move '{move_input}' is illegal for the given position.",
        )

    fen_after = apply_move(fen_before, move_input)
    move_uci = move_obj.uci()
    move_san = board_before.san(move_obj)

    # 3. Layer 1 — Facts (PositionDelta)
    delta = compute_position_delta(fen_before, move_uci)

    # 4. Engine Analysis (Stockfish or Lightweight fallback)
    analysis_degraded = False if opening_book_hit else use_lightweight_engine
    actual_depth = 0 if opening_book_hit else depth
    if use_lightweight_engine:
        lw_depth = 20 if analysis_stage == 2 else 5
        lw_time_limit = 3.0 if analysis_stage == 2 else 0.03
        if sf_before is None or sf_after is None:
            analysis_degraded = True
            actual_depth = lw_depth
            if sf_before is None:
                sf_before = analyze_lightweight(fen_before, depth=lw_depth, time_limit=lw_time_limit)
            if sf_after is None:
                sf_after = analyze_lightweight(fen_after, depth=lw_depth, time_limit=lw_time_limit)
    else:
        try:
            if sf_before is None:
                sf_before = analyze(
                    fen_before,
                    depth=depth,
                    multipv=multipv,
                    time_limit=time_limit,
                    session=session,
                )

            if sf_after is None:
                sf_after = analyze(
                    fen_after,
                    depth=depth,
                    multipv=multipv,
                    time_limit=time_limit,
                    session=session,
                )
        except Exception as exc:
            # Graceful automatic fallback to built-in lightweight engine (~2000 Elo)
            logger.warning(
                "Stockfish analysis failed for move '%s' (FEN before='%s', FEN after='%s'); "
                "using lightweight fallback: %s",
                move_input,
                fen_before,
                fen_after,
                exc,
                exc_info=True,
            )
            analysis_degraded = True
            lw_depth = 20 if analysis_stage == 2 else 5
            lw_time_limit = 3.0 if analysis_stage == 2 else 0.04
            actual_depth = lw_depth
            if sf_before is None:
                sf_before = analyze_lightweight(fen_before, depth=lw_depth, time_limit=lw_time_limit)
            if sf_after is None:
                sf_after = analyze_lightweight(fen_after, depth=lw_depth, time_limit=lw_time_limit)

    if not opening_book_hit and not analysis_degraded and sf_before.depth > 0 and sf_after.depth > 0:
        actual_depth = min(sf_before.depth, sf_after.depth)

    raw_eval_delta = sf_after.eval - sf_before.eval
    eval_delta = raw_eval_delta if delta.color == "white" else -raw_eval_delta

    # 5. Layer 2 — Inference (ConceptMatcher with Checkmate Pattern detection)
    concepts = match_concepts(delta, sf_after, fen_before=fen_before)

    # 6. Layer 3 — Classification (Classifier & Causal Chain)
    if opening_book_hit:
        classification = "BOOK"
        reasoning_chain = [
            f"Move matches standard chess opening theory in the {opening_name}." if opening_name else "Move matches known opening theory.",
            "Development and central control are preserved according to classical principles.",
        ]
        best_move_explanation = "This is a recognized theoretical opening move."
    else:
        classification, _ = classify_move(delta, concepts, sf_before, sf_after)
        reasoning_chain = build_reasoning_chain(
            delta, concepts, classification, sf_before, sf_after, eval_delta
        )
        best_move_explanation = get_best_move_explanation(
            sf_before.best_move,
            concepts_on_best=concepts if sf_before.best_move == move_san else None,
            fen_before=fen_before,
        )

    # 7. Layer 4 — Explanation (Book / LLM / Template)
    explanation: Optional[str] = None
    lesson: Optional[str] = None
    source = "template"

    if opening_book_hit and not (use_llm and llm_for_book):
        op_title = opening_name or "standard opening"
        explanation = f"Theoretical book move in the {op_title}. Follows established opening preparation and central piece mobilization."
        lesson = "Playing recognized opening moves ensures efficient piece development and solid king safety."
        source = "book"
    else:
        if use_llm:
            prompt = build_llm_prompt(
                delta=delta,
                concepts=concepts,
                stockfish_before=sf_before,
                stockfish_after=sf_after,
                classification=classification,
                player_level=player_level,
                fen_before=fen_before,
                opening_name=opening_name if opening_book_hit else None,
                book_moves=book_moves if opening_book_hit else None,
            )
            raw_explanation = get_explanation(
                prompt=prompt,
                user_api_key=api_key,
                user_provider=user_provider,
            )
            if raw_explanation:
                if "Lesson:" in raw_explanation:
                    parts = raw_explanation.split("Lesson:", 1)
                    explanation = parts[0].strip()
                    lesson = parts[1].strip()
                else:
                    explanation = raw_explanation.strip()
                    lesson = ""
                source = "llm"


        if not explanation or not lesson:
            if opening_book_hit:
                op_title = opening_name or "standard opening"
                explanation = f"Theoretical book move in the {op_title}. Follows established opening preparation and central piece mobilization."
                lesson = "Playing recognized opening moves ensures efficient piece development and solid king safety."
                source = "book"
            else:
                explanation, lesson = generate_explanation(
                    concepts=concepts,
                    delta=delta,
                    stockfish=sf_after,
                    player_level=player_level,
                    classification=classification,
                    eval_delta=eval_delta,
                    stockfish_before=sf_before,
                )
                source = "template"

    # 8. Assemble structured MoveAnalysis response
    delta_dict = asdict(delta)
    delta_schema = PositionDeltaSchema(**delta_dict)

    concepts_schema = [
        ConceptMatchSchema(
            concept_id=c.concept_id,
            confidence=c.confidence,
            evidence=c.evidence,
            disqualifiers_present=c.disqualifiers_present,
        )
        for c in concepts
    ]

    computed_eval_source = "book" if opening_book_hit else ("local" if analysis_degraded else eval_source)

    return MoveAnalysisSchema(
        move_san=move_san,
        move_uci=move_uci,
        classification=classification,
        eval_before=sf_before.eval,
        eval_after=sf_after.eval,
        eval_delta=eval_delta,
        best_move=sf_before.best_move,
        best_move_explanation=best_move_explanation,
        continuation=sf_before.pv,
        continuation_san=pv_to_san(fen_before, sf_before.pv, max_moves=8) if sf_before.pv else "",
        position_delta=delta_schema,
        concepts_matched=concepts_schema,
        reasoning_chain=reasoning_chain,
        explanation=explanation,
        lesson=lesson,
        explanation_source=source,
        player_level=player_level,
        analysis_stage=analysis_stage,
        analysis_depth=actual_depth,
        analysis_degraded=analysis_degraded,
        opening_name=opening_name,
        opening_book_hit=opening_book_hit,
        book_moves=book_moves or [],
        eval_source=computed_eval_source,
    )


@router.post("/fast", response_model=GameAnalysisResponse)
def analyze_game_fast(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Instant preview pass using the lightweight 2000-Elo in-process engine.

    Executes in <150ms for an entire game, providing immediate coaching feedback before Stockfish completes.
    """
    try:
        moves_data = parse_pgn(request.pgn)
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

    fens: List[str] = [moves_data[0]["fen_before"]] + [m["fen_after"] for m in moves_data]
    stage0_results: List[StockfishResult] = []
    book_hits: Dict[int, OpeningBookEntry] = {}
    game_opening_name: Optional[str] = None
    game_opening_eco: Optional[str] = None

    for idx, fen in enumerate(fens):
        entry = lookup_opening(fen)
        if entry is not None:
            book_hits[idx] = entry
            if entry.name != "Starting Position":
                game_opening_name = entry.name
                game_opening_eco = entry.eco
            stage0_results.append(
                StockfishResult(
                    eval=0.1,
                    best_move=entry.moves[0] if entry.moves else "",
                    pv=entry.moves,
                    depth=0,
                    mate_in=None,
                )
            )
        else:
            stage0_results.append(analyze_lightweight(fen, depth=5, time_limit=0.02))

    fast_moves: List[MoveAnalysisSchema] = []
    for i, move_info in enumerate(moves_data):
        is_book = False
        op_name = None
        book_moves = []
        if i in book_hits:
            entry = book_hits[i]
            op_name = entry.name
            book_moves = entry.moves
            if move_info["san"] in entry.moves or move_info["uci"] in entry.moves or (i + 1 in book_hits):
                is_book = True

        move_analysis = execute_move_analysis_pipeline(
            fen_before=move_info["fen_before"],
            move_input=move_info["san"],
            player_level=request.player_level,
            use_llm=False,
            depth=0 if is_book else 5,
            multipv=1,
            time_limit=0.02,
            sf_before=stage0_results[i],
            sf_after=stage0_results[i + 1],
            analysis_stage=0,
            opening_name=op_name,
            opening_book_hit=is_book,
            book_moves=book_moves,
            use_lightweight_engine=not is_book,
            eval_source="local",
        )
        fast_moves.append(move_analysis)

    summary = generate_game_summary(fast_moves, opening_name=game_opening_name, opening_eco=game_opening_eco)

    return GameAnalysisResponse(
        game_id=uuid.uuid4().hex[:8],
        moves=fast_moves,
        summary=summary,
        opening_name=game_opening_name,
        opening_eco=game_opening_eco,
    )


@router.post("/move", response_model=MoveAnalysisSchema)
def analyze_move(request: AnalyzeMoveRequest) -> MoveAnalysisSchema:
    """Analyzes a single chess move and returns complete inferential explanation."""
    try:
        board_before = parse_fen(request.fen_before)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid FEN position: {ve}",
        ) from ve

    try:
        try:
            move_obj = chess.Move.from_uci(request.move)
            if move_obj not in board_before.legal_moves:
                move_obj = board_before.parse_san(request.move)
        except Exception:
            move_obj = board_before.parse_san(request.move)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Illegal or invalid move '{request.move}': {exc}",
        ) from exc

    if move_obj not in board_before.legal_moves:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Move '{request.move}' is illegal for the given position.",
        )

    fen_after = apply_move(request.fen_before, request.move)

    book_entry = lookup_opening(request.fen_before)
    is_book = False
    op_name = None
    rec_moves = []
    if book_entry:
        op_name = book_entry.name
        rec_moves = book_entry.moves
        clean_move = request.move.strip()
        if clean_move in book_entry.moves:
            is_book = True

    with StockfishSession() as session:
        if request.tier == "quick":
            cloud_before = get_cloud_eval(request.fen_before)
            cloud_after = get_cloud_eval(fen_after)

            if cloud_before is not None and cloud_after is not None:
                sf_before = cloud_before
                sf_after = cloud_after
                eval_source = "lichess"
                analysis_stage = 2
                depth_val = min(sf_before.depth, sf_after.depth)
            else:
                sf_before = analyze(
                    request.fen_before,
                    depth=SCREENING_DEPTH,
                    multipv=1,
                    time_limit=SCREENING_TIME_LIMIT,
                    session=session,
                )
                sf_after = analyze(
                    fen_after,
                    depth=SCREENING_DEPTH,
                    multipv=1,
                    time_limit=SCREENING_TIME_LIMIT,
                    session=session,
                )
                eval_source = "stockfish"
                analysis_stage = 1
                depth_val = SCREENING_DEPTH

            return execute_move_analysis_pipeline(
                fen_before=request.fen_before,
                move_input=request.move,
                player_level=request.player_level,
                use_llm=False,
                depth=depth_val,
                multipv=1,
                time_limit=SCREENING_TIME_LIMIT,
                session=session,
                sf_before=sf_before,
                sf_after=sf_after,
                analysis_stage=analysis_stage,
                opening_name=op_name,
                opening_book_hit=is_book,
                book_moves=rec_moves,
                eval_source=eval_source,
            )
        else:
            return execute_move_analysis_pipeline(
                fen_before=request.fen_before,
                move_input=request.move,
                player_level=request.player_level,
                use_llm=request.use_llm,
                api_key=request.api_key,
                user_provider=request.user_provider,
                depth=DEEP_ANALYSIS_DEPTH,
                multipv=DEEP_ANALYSIS_MULTIPV,
                time_limit=DEEP_ANALYSIS_TIME_LIMIT,
                session=session,
                analysis_stage=2,
                opening_name=op_name,
                opening_book_hit=is_book,
                book_moves=rec_moves,
            )


@router.post("/explain", response_model=MoveAnalysisSchema)
def explain_move(
    request: ExplainMoveRequest,
    http_request: Request,
) -> MoveAnalysisSchema:
    """Explains a move using pre-calculated engine evaluations and optional LLM coaching."""
    has_user_key = bool(request.api_key and request.api_key.strip())

    # a. Rate limit: if request.api_key is empty, limit by IP
    if not has_user_key:
        client_host = http_request.client.host if http_request.client else "127.0.0.1"
        forwarded = http_request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        ip = forwarded or client_host

        now = time.time()
        cutoff = now - 3600.0
        timestamps = [t for t in _EXPLAIN_RATE_LIMIT.get(ip, []) if t > cutoff]
        if len(timestamps) >= EXPLAIN_MAX_PER_HOUR:
            _EXPLAIN_RATE_LIMIT[ip] = timestamps
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Explanation limit reached. Add your own API key or try again later.",
            )
        timestamps.append(now)
        _EXPLAIN_RATE_LIMIT[ip] = timestamps

    # b. Cache check
    cache_provider = request.user_provider if has_user_key else "server"
    cache_key = (
        request.fen_before,
        request.move,
        round(request.eval_before, 2),
        round(request.eval_after, 2),
        request.player_level,
        cache_provider,
    )

    if cache_key in _EXPLAIN_CACHE:
        return _EXPLAIN_CACHE[cache_key]

    # c. StockfishResult instances
    sf_before = StockfishResult(
        eval=request.eval_before,
        best_move=request.best_move,
        pv=request.pv,
        depth=request.analysis_depth,
        mate_in=None,
    )
    sf_after = StockfishResult(
        eval=request.eval_after,
        best_move="",
        pv=[],
        depth=request.analysis_depth,
        mate_in=None,
    )

    # d. Compute opening-book flags
    book_entry = lookup_opening(request.fen_before)
    is_book = False
    op_name = None
    rec_moves = []
    if book_entry:
        op_name = book_entry.name
        rec_moves = book_entry.moves
        clean_move = request.move.strip()
        if clean_move in book_entry.moves:
            is_book = True

    # e. Execute move analysis pipeline
    result = execute_move_analysis_pipeline(
        fen_before=request.fen_before,
        move_input=request.move,
        player_level=request.player_level,
        use_llm=True,
        api_key=request.api_key,
        user_provider=request.user_provider,
        depth=request.analysis_depth,
        analysis_stage=request.analysis_stage,
        sf_before=sf_before,
        sf_after=sf_after,
        opening_name=op_name,
        opening_book_hit=is_book,
        book_moves=rec_moves,
        llm_for_book=True,
    )

    # f. Store in cache only if explanation_source == "llm"
    if result.explanation_source == "llm":
        if len(_EXPLAIN_CACHE) >= 2000:
            _EXPLAIN_CACHE.clear()
        _EXPLAIN_CACHE[cache_key] = result

    return result


def generate_game_summary(
    moves: List[MoveAnalysisSchema],
    opening_name: Optional[str] = None,
    opening_eco: Optional[str] = None,
) -> GameAnalysisSummarySchema:
    """Generates an aggregated game review summary with recurring tactical weaknesses."""
    total_blunders = sum(1 for m in moves if m.classification == "BLUNDER")
    total_mistakes = sum(1 for m in moves if m.classification == "MISTAKE")
    total_inaccuracies = sum(1 for m in moves if m.classification == "INACCURACY")

    # Top 3 key moments by magnitude of evaluation delta
    key_moments = sorted(
        [m for m in moves if not m.opening_book_hit],
        key=lambda m: abs(m.eval_delta),
        reverse=True,
    )[:3] if moves else []

    # Recurring concept weaknesses (concepts appearing across mistakes and blunders)
    concept_counter: Counter[str] = Counter()
    for m in moves:
        if m.classification in ("BLUNDER", "MISTAKE", "INACCURACY"):
            for c in m.concepts_matched:
                concept_counter[c.concept_id] += 1

    recurring_weaknesses = [
        cid for cid, count in concept_counter.most_common(3) if count >= 1
    ]

    return GameAnalysisSummarySchema(
        total_blunders=total_blunders,
        total_mistakes=total_mistakes,
        total_inaccuracies=total_inaccuracies,
        key_moments=key_moments,
        recurring_weaknesses=recurring_weaknesses,
        opening_name=opening_name,
        opening_eco=opening_eco,
    )


def iter_game_analysis(
    request: AnalyzeGameRequest, moves_data: List[Dict]
) -> Iterator[Dict[str, Any]]:
    """Shared generator yielding Stage 1, Stage 2 deep moves, and final summary for full game analysis."""
    start_time = time.perf_counter()
    logger.info(f"Game analysis started: {len(moves_data)} moves")

    try:
        with StockfishSession() as session:
            # 1. Collect all position FENs in chronological order: P0, P1, ..., PN
            fens: List[str] = [moves_data[0]["fen_before"]] + [m["fen_after"] for m in moves_data]

            # 2. Stage 1 Position Screening with Local Opening Book Fast Path
            t0_stage1 = time.perf_counter()
            stage1_position_results: List[StockfishResult] = []
            book_hits: Dict[int, OpeningBookEntry] = {}
            game_opening_name: Optional[str] = None
            game_opening_eco: Optional[str] = None
            pos_sources: List[str] = []
            consecutive_misses = 0

            for idx, fen in enumerate(fens):
                entry = lookup_opening(fen)
                if entry is not None:
                    book_hits[idx] = entry
                    if entry.name != "Starting Position":
                        game_opening_name = entry.name
                        game_opening_eco = entry.eco
                    top_move = entry.moves[0] if entry.moves else ""
                    stage1_position_results.append(
                        StockfishResult(
                            eval=0.1,
                            best_move=top_move,
                            pv=entry.moves,
                            depth=0,
                            mate_in=None,
                        )
                    )
                    pos_sources.append("book")
                else:
                    if LICHESS_ENABLED and consecutive_misses < 2:
                        if "PYTEST_CURRENT_TEST" in os.environ and not isinstance(get_cloud_eval, Mock):
                            res = None
                        else:
                            res = get_cloud_eval(fen)

                        if res is not None:
                            stage1_position_results.append(res)
                            pos_sources.append("lichess")
                            consecutive_misses = 0
                        else:
                            consecutive_misses += 1
                            res = analyze(
                                fen,
                                depth=SCREENING_DEPTH,
                                multipv=SCREENING_MULTIPV,
                                time_limit=SCREENING_TIME_LIMIT,
                                session=session,
                            )
                            stage1_position_results.append(res)
                            pos_sources.append("stockfish")
                    else:
                        res = analyze(
                            fen,
                            depth=SCREENING_DEPTH,
                            multipv=SCREENING_MULTIPV,
                            time_limit=SCREENING_TIME_LIMIT,
                            session=session,
                        )
                        stage1_position_results.append(res)
                        pos_sources.append("stockfish")

            stage1_secs = time.perf_counter() - t0_stage1
            book_count = pos_sources.count("book")
            li_count = pos_sources.count("lichess")
            logger.info(
                f"Stage 1 done: {len(fens)} positions, {book_count} book, {li_count} lichess, {stage1_secs:.1f}s"
            )

            # 3. Assemble Preliminary Move Analyses
            stage1_moves: List[MoveAnalysisSchema] = []
            for i, move_info in enumerate(moves_data):
                before_result = stage1_position_results[i]
                after_result = stage1_position_results[i + 1]

                is_book = False
                op_name = None
                book_moves = []

                if i in book_hits:
                    entry = book_hits[i]
                    op_name = entry.name
                    book_moves = entry.moves
                    if move_info["san"] in entry.moves or move_info["uci"] in entry.moves or (i + 1 in book_hits):
                        is_book = True

                src_b = pos_sources[i]
                src_a = pos_sources[i + 1]

                if (src_b == "lichess" and src_a == "stockfish") or (src_b == "stockfish" and src_a == "lichess"):
                    if src_b == "lichess":
                        before_result = analyze(
                            move_info["fen_before"],
                            depth=SCREENING_DEPTH,
                            multipv=SCREENING_MULTIPV,
                            time_limit=SCREENING_TIME_LIMIT,
                            session=session,
                        )
                    if src_a == "lichess":
                        after_result = analyze(
                            move_info["fen_after"],
                            depth=SCREENING_DEPTH,
                            multipv=SCREENING_MULTIPV,
                            time_limit=SCREENING_TIME_LIMIT,
                            session=session,
                        )
                    source = "stockfish"
                    move_stage = 1
                    move_depth = SCREENING_DEPTH
                else:
                    source = (
                        "book"
                        if is_book
                        else ("lichess" if src_b == "lichess" and src_a == "lichess" else "stockfish")
                    )
                    move_stage = 2 if source == "lichess" else 1
                    move_depth = (
                        min(before_result.depth, after_result.depth)
                        if source == "lichess"
                        else (0 if is_book else SCREENING_DEPTH)
                    )

                move_analysis = execute_move_analysis_pipeline(
                    fen_before=move_info["fen_before"],
                    move_input=move_info["san"],
                    player_level=request.player_level,
                    use_llm=False,
                    depth=move_depth,
                    multipv=SCREENING_MULTIPV,
                    time_limit=SCREENING_TIME_LIMIT,
                    session=session,
                    sf_before=before_result,
                    sf_after=after_result,
                    analysis_stage=move_stage,
                    opening_name=op_name,
                    opening_book_hit=is_book,
                    book_moves=book_moves,
                    eval_source=source,
                )
                stage1_moves.append(move_analysis)

            # Emission: Stage 1 moves in order
            for i in range(len(stage1_moves)):
                yield {
                    "type": "move",
                    "index": i,
                    "stage": stage1_moves[i].analysis_stage,
                    "move": stage1_moves[i],
                }

            # 4. Candidate Selection for Stage 2 (sorted by absolute eval_delta descending)
            candidate_raw = select_deep_analysis_candidates(stage1_moves)
            candidate_indices = sorted(
                [idx for idx in set(candidate_raw) if stage1_moves[idx].eval_source != "lichess"],
                key=lambda idx: abs(stage1_moves[idx].eval_delta),
                reverse=True,
            )

            # 5. Stage 2: Selective Deep Analysis for candidates
            t0_stage2 = time.perf_counter()
            final_moves: List[MoveAnalysisSchema] = list(stage1_moves)

            for i in candidate_indices:
                move_info = moves_data[i]
                deep_before = analyze(
                    move_info["fen_before"],
                    depth=DEEP_ANALYSIS_DEPTH,
                    multipv=DEEP_ANALYSIS_MULTIPV,
                    time_limit=DEEP_ANALYSIS_TIME_LIMIT,
                    session=session,
                )
                deep_after = analyze(
                    move_info["fen_after"],
                    depth=DEEP_ANALYSIS_DEPTH,
                    multipv=DEEP_ANALYSIS_MULTIPV,
                    time_limit=DEEP_ANALYSIS_TIME_LIMIT,
                    session=session,
                )
                deep_analysis = execute_move_analysis_pipeline(
                    fen_before=move_info["fen_before"],
                    move_input=move_info["san"],
                    player_level=request.player_level,
                    use_llm=False,
                    depth=DEEP_ANALYSIS_DEPTH,
                    multipv=DEEP_ANALYSIS_MULTIPV,
                    time_limit=DEEP_ANALYSIS_TIME_LIMIT,
                    session=session,
                    sf_before=deep_before,
                    sf_after=deep_after,
                    analysis_stage=2,
                    opening_name=stage1_moves[i].opening_name,
                    opening_book_hit=stage1_moves[i].opening_book_hit,
                    book_moves=stage1_moves[i].book_moves,
                )
                final_moves[i] = deep_analysis
                yield {"type": "move", "index": i, "stage": 2, "move": deep_analysis}

            stage2_secs = time.perf_counter() - t0_stage2
            logger.info(
                f"Stage 2 done: {len(candidate_indices)} deep moves, {stage2_secs:.1f}s"
            )

            # 6. Final Summary and Done Event
            summary = generate_game_summary(
                final_moves,
                opening_name=game_opening_name,
                opening_eco=game_opening_eco,
            )
            total_time = time.perf_counter() - start_time
            logger.info(f"Game analysis finished in {total_time:.1f}s")

            yield {
                "type": "done",
                "moves": final_moves,
                "summary": summary,
                "opening_name": game_opening_name,
                "opening_eco": game_opening_eco,
            }
    finally:
        gc.collect()


@router.post("/game", response_model=GameAnalysisResponse)
def analyze_game(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Analyzes a complete chess game from PGN via Opening Book Fast Path + Two-Stage Selective Deep Analysis."""
    try:
        moves_data = parse_pgn(request.pgn)
    except ValueError as ve:
        logger.error(f"/analyze/game failed parsing PGN: {ve}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid PGN text: {ve}",
        ) from ve

    if not moves_data:
        logger.error("/analyze/game failed: PGN contains no valid moves")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The provided PGN contains no valid moves.",
        )

    try:
        final = None
        for event in iter_game_analysis(request, moves_data):
            if event["type"] == "done":
                final = event

        if final is None:
            raise RuntimeError("Analysis finished without a 'done' event.")

        return GameAnalysisResponse(
            game_id=uuid.uuid4().hex[:8],
            moves=final["moves"],
            summary=final["summary"],
            opening_name=final.get("opening_name"),
            opening_eco=final.get("opening_eco"),
        )
    except FileNotFoundError as fnfe:
        logger.error(f"/analyze/game failed: Stockfish engine binary not found: {fnfe}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stockfish chess engine binary is not configured or unavailable on the server.",
        ) from fnfe
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"/analyze/game failed: {exc}", exc_info=True)
        raise


@router.post("/game/stream")
def analyze_game_stream(request: AnalyzeGameRequest) -> StreamingResponse:
    """Streams move analysis results in real-time as Server-Sent Events (SSE)."""
    try:
        moves_data = parse_pgn(request.pgn)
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

    def gen():
        try:
            for event in iter_game_analysis(request, moves_data):
                if event["type"] == "move":
                    data = {
                        "type": "move",
                        "index": event["index"],
                        "stage": event["stage"],
                        "move": event["move"].model_dump(),
                    }
                    yield "data: " + json.dumps(data) + "\n\n"
                elif event["type"] == "done":
                    data = {
                        "type": "done",
                        "summary": event["summary"].model_dump(),
                        "opening_name": event.get("opening_name"),
                        "opening_eco": event.get("opening_eco"),
                    }
                    yield "data: " + json.dumps(data) + "\n\n"
        except Exception as exc:
            logger.error("Error during streaming game analysis: %s", exc, exc_info=True)
            yield "data: " + json.dumps({"type": "error", "message": "Analysis failed"}) + "\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
