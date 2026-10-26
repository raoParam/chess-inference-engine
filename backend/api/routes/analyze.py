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
import time
import uuid
from typing import Dict, List, Optional

import chess
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

from backend.config import (
    DEEP_ANALYSIS_DEPTH,
    DEEP_ANALYSIS_MULTIPV,
    DEEP_ANALYSIS_TIME_LIMIT,
    DEFAULT_MOVE_TIME_LIMIT,
    LLM_MAX_CALLS_PER_GAME,
    LLM_ONLY_FOR_BLUNDERS,
    SCREENING_DEPTH,
    SCREENING_MULTIPV,
    SCREENING_TIME_LIMIT,
    STOCKFISH_DEPTH,
    STOCKFISH_MULTIPV,
)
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
    GameAnalysisResponse,
    GameAnalysisSummarySchema,
    MoveAnalysisSchema,
    PositionDeltaSchema,
    StockfishResult,
)

router = APIRouter(prefix="/analyze", tags=["analyze"])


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

    if opening_book_hit:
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
        analysis_stage=2,
        opening_name=op_name,
        opening_book_hit=is_book,
        book_moves=rec_moves,
    )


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


@router.post("/game", response_model=GameAnalysisResponse)
def analyze_game(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Analyzes a complete chess game from PGN via Opening Book Fast Path + Two-Stage Selective Deep Analysis."""
    route_start_time = time.perf_counter()
    try:
        moves_data = parse_pgn(request.pgn)
    except ValueError as ve:
        total_time = time.perf_counter() - route_start_time
        logger.error(f"/analyze/game failed parsing PGN after {total_time:.3f}s: {ve}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid PGN text: {ve}",
        ) from ve

    if not moves_data:
        total_time = time.perf_counter() - route_start_time
        logger.error(f"/analyze/game failed after {total_time:.3f}s: PGN contains no valid moves")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The provided PGN contains no valid moves.",
        )

    logger.info(
        f"Starting /analyze/game route for {len(moves_data)} moves "
        f"(player_level='{request.player_level}', use_llm={request.use_llm})"
    )

    llm_calls_made = 0

    try:
        with StockfishSession() as session:
            # -------------------------------------------------------------------
            # 1. Collect all position FENs in chronological order: P0, P1, ..., PN
            # -------------------------------------------------------------------
            fens: List[str] = [moves_data[0]["fen_before"]] + [m["fen_after"] for m in moves_data]

            # -------------------------------------------------------------------
            # 2. Stage 1 Position Screening with Local Opening Book Fast Path
            # -------------------------------------------------------------------
            stage1_position_results: List[StockfishResult] = []
            book_hits: Dict[int, OpeningBookEntry] = {}
            game_opening_name: Optional[str] = None
            game_opening_eco: Optional[str] = None

            for idx, fen in enumerate(fens):
                move_label = f"move {idx}" if idx > 0 else "initial position"
                entry = lookup_opening(fen)
                if entry is not None:
                    # Opening Book Hit: bypass Stockfish screening!
                    book_hits[idx] = entry
                    if entry.name != "Starting Position":
                        game_opening_name = entry.name
                        game_opening_eco = entry.eco

                    top_move = entry.moves[0] if entry.moves else ""
                    logger.info(
                        f"Stage 1 screening: Position {idx}/{len(fens) - 1} ({move_label}) "
                        f"matched opening book '{entry.name}'"
                    )
                    stage1_position_results.append(
                        StockfishResult(
                            eval=0.1,
                            best_move=top_move,
                            pv=entry.moves,
                            depth=0,
                            mate_in=None,
                        )
                    )
                else:
                    # Check cache status prior to analyze call
                    try:
                        b = chess.Board(fen)
                        cache_key = (b.epd(), SCREENING_DEPTH, SCREENING_MULTIPV)
                    except Exception:
                        cache_key = (fen, SCREENING_DEPTH, SCREENING_MULTIPV)

                    is_cache_hit = cache_key in session._cache
                    cache_status = "CACHE HIT" if is_cache_hit else "CACHE MISS"

                    # Book Miss: Run Stage 1 Stockfish screening
                    logger.info(
                        f"Stage 1 screening: Starting analysis for position {idx}/{len(fens) - 1} "
                        f"({move_label}, depth={SCREENING_DEPTH}) | FEN: {fen} | {cache_status} | cache_key: {cache_key}"
                    )
                    t0_stage1 = time.perf_counter()
                    res = analyze(
                        fen,
                        depth=SCREENING_DEPTH,
                        multipv=SCREENING_MULTIPV,
                        time_limit=SCREENING_TIME_LIMIT,
                        session=session,
                    )
                    elapsed_stage1 = time.perf_counter() - t0_stage1
                    logger.info(
                        f"Stage 1 screening: Completed position {idx}/{len(fens) - 1} "
                        f"({move_label}) in {elapsed_stage1:.3f}s (eval={res.eval}, best_move='{res.best_move}')"
                    )
                    stage1_position_results.append(res)

            # -------------------------------------------------------------------
            # 3. Assemble Preliminary Move Analyses
            # -------------------------------------------------------------------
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

                move_analysis = execute_move_analysis_pipeline(
                    fen_before=move_info["fen_before"],
                    move_input=move_info["san"],
                    player_level=request.player_level,
                    use_llm=False,
                    api_key=request.api_key,
                    user_provider=request.user_provider,
                    depth=0 if is_book else SCREENING_DEPTH,
                    multipv=SCREENING_MULTIPV,
                    time_limit=SCREENING_TIME_LIMIT,
                    session=session,
                    sf_before=before_result,
                    sf_after=after_result,
                    analysis_stage=1,
                    opening_name=op_name,
                    opening_book_hit=is_book,
                    book_moves=book_moves,
                )
                stage1_moves.append(move_analysis)

            # -------------------------------------------------------------------
            # 4. Candidate Selection for Stage 2
            # -------------------------------------------------------------------
            candidate_indices = set(select_deep_analysis_candidates(stage1_moves))
            logger.info(
                f"Stage 2 candidate selection: Selected {len(candidate_indices)} candidate move(s) "
                f"for deep analysis (indices: {sorted(list(candidate_indices))})"
            )

            # -------------------------------------------------------------------
            # 5. Stage 2: Selective Deep Analysis (depth=20, multipv=3) ONLY for candidates
            # -------------------------------------------------------------------
            final_moves: List[MoveAnalysisSchema] = list(stage1_moves)

            for i in range(len(moves_data)):
                move_info = moves_data[i]
                if i in candidate_indices:
                    # Authoritative deep re-evaluation of candidate move positions
                    logger.info(
                        f"Stage 2 deep analysis: Starting deep analysis for move {i + 1}/{len(moves_data)} "
                        f"({move_info['san']}, depth={DEEP_ANALYSIS_DEPTH}, limit={DEEP_ANALYSIS_TIME_LIMIT}s)..."
                    )
                    t0_deep = time.perf_counter()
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

                    allow_llm = request.use_llm and (llm_calls_made < LLM_MAX_CALLS_PER_GAME)
                    deep_analysis = execute_move_analysis_pipeline(
                        fen_before=move_info["fen_before"],
                        move_input=move_info["san"],
                        player_level=request.player_level,
                        use_llm=allow_llm,
                        api_key=request.api_key,
                        user_provider=request.user_provider,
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

                    if deep_analysis.explanation_source == "llm":
                        llm_calls_made += 1

                    final_moves[i] = deep_analysis
                    elapsed_deep = time.perf_counter() - t0_deep
                    logger.info(
                        f"Stage 2 deep analysis: Completed deep analysis for move {i + 1}/{len(moves_data)} "
                        f"({move_info['san']}) in {elapsed_deep:.3f}s "
                        f"(classification={deep_analysis.classification}, eval_delta={deep_analysis.eval_delta})"
                    )
                else:
                    # Non-candidate moves retain Stage 1 results, optionally invoking LLM if requested
                    is_eligible_for_llm = (not LLM_ONLY_FOR_BLUNDERS) or (final_moves[i].classification in ("BLUNDER", "MISTAKE"))
                    if request.use_llm and (llm_calls_made < LLM_MAX_CALLS_PER_GAME) and is_eligible_for_llm:
                        allow_llm = True
                        updated_move = execute_move_analysis_pipeline(
                            fen_before=move_info["fen_before"],
                            move_input=move_info["san"],
                            player_level=request.player_level,
                            use_llm=allow_llm,
                            api_key=request.api_key,
                            user_provider=request.user_provider,
                            depth=SCREENING_DEPTH,
                            multipv=SCREENING_MULTIPV,
                            time_limit=SCREENING_TIME_LIMIT,
                            session=session,
                            sf_before=stage1_position_results[i],
                            sf_after=stage1_position_results[i + 1],
                            analysis_stage=1,
                            opening_name=stage1_moves[i].opening_name,
                            opening_book_hit=stage1_moves[i].opening_book_hit,
                            book_moves=stage1_moves[i].book_moves,
                        )
                        if updated_move.explanation_source == "llm":
                            llm_calls_made += 1
                        final_moves[i] = updated_move

    except FileNotFoundError as fnfe:
        total_time = time.perf_counter() - route_start_time
        logger.error(f"/analyze/game failed after {total_time:.3f}s: Stockfish engine binary not found: {fnfe}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stockfish chess engine binary is not configured or unavailable on the server.",
        ) from fnfe
    except Exception as exc:
        total_time = time.perf_counter() - route_start_time
        logger.error(f"/analyze/game failed after {total_time:.3f}s: {exc}", exc_info=True)
        raise
    finally:
        gc.collect()

    summary = generate_game_summary(final_moves, opening_name=game_opening_name, opening_eco=game_opening_eco)
    total_time = time.perf_counter() - route_start_time
    logger.info(f"Finished /analyze/game successfully for {len(moves_data)} moves in {total_time:.3f}s")

    return GameAnalysisResponse(
        game_id=uuid.uuid4().hex[:8],
        moves=final_moves,
        summary=summary,
        opening_name=game_opening_name,
        opening_eco=game_opening_eco,
    )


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

    def event_generator():
        llm_calls_made = 0
        try:
            with StockfishSession() as session:
                # 1. Collect all position FENs in chronological order: P0, P1, ..., PN
                fens: List[str] = [moves_data[0]["fen_before"]] + [m["fen_after"] for m in moves_data]

                # 2. Stage 1 Position Screening with Local Opening Book Fast Path
                stage1_position_results: List[StockfishResult] = []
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
                    else:
                        res = analyze(
                            fen,
                            depth=SCREENING_DEPTH,
                            multipv=SCREENING_MULTIPV,
                            time_limit=SCREENING_TIME_LIMIT,
                            session=session,
                        )
                        stage1_position_results.append(res)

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

                    move_analysis = execute_move_analysis_pipeline(
                        fen_before=move_info["fen_before"],
                        move_input=move_info["san"],
                        player_level=request.player_level,
                        use_llm=False,
                        api_key=request.api_key,
                        user_provider=request.user_provider,
                        depth=0 if is_book else SCREENING_DEPTH,
                        multipv=SCREENING_MULTIPV,
                        time_limit=SCREENING_TIME_LIMIT,
                        session=session,
                        sf_before=before_result,
                        sf_after=after_result,
                        analysis_stage=1,
                        opening_name=op_name,
                        opening_book_hit=is_book,
                        book_moves=book_moves,
                    )
                    stage1_moves.append(move_analysis)

                # 4. Candidate Selection for Stage 2
                candidate_indices = set(select_deep_analysis_candidates(stage1_moves))

                # 5. Stage 2: Selective Deep Analysis ONLY for candidates & yield SSE events
                final_moves: List[MoveAnalysisSchema] = []

                for i in range(len(moves_data)):
                    move_info = moves_data[i]
                    if i in candidate_indices:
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

                        allow_llm = request.use_llm and (llm_calls_made < LLM_MAX_CALLS_PER_GAME)
                        deep_analysis = execute_move_analysis_pipeline(
                            fen_before=move_info["fen_before"],
                            move_input=move_info["san"],
                            player_level=request.player_level,
                            use_llm=allow_llm,
                            api_key=request.api_key,
                            user_provider=request.user_provider,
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

                        if deep_analysis.explanation_source == "llm":
                            llm_calls_made += 1

                        final_moves.append(deep_analysis)
                        move_dict = deep_analysis.model_dump() if hasattr(deep_analysis, "model_dump") else deep_analysis.dict()
                        yield f"data: {json.dumps(move_dict)}\n\n"
                    else:
                        current_move = stage1_moves[i]
                        is_eligible_for_llm = (not LLM_ONLY_FOR_BLUNDERS) or (current_move.classification in ("BLUNDER", "MISTAKE"))
                        if request.use_llm and (llm_calls_made < LLM_MAX_CALLS_PER_GAME) and is_eligible_for_llm:
                            allow_llm = True
                            updated_move = execute_move_analysis_pipeline(
                                fen_before=move_info["fen_before"],
                                move_input=move_info["san"],
                                player_level=request.player_level,
                                use_llm=allow_llm,
                                api_key=request.api_key,
                                user_provider=request.user_provider,
                                depth=SCREENING_DEPTH,
                                multipv=SCREENING_MULTIPV,
                                time_limit=SCREENING_TIME_LIMIT,
                                session=session,
                                sf_before=stage1_position_results[i],
                                sf_after=stage1_position_results[i + 1],
                                analysis_stage=1,
                                opening_name=stage1_moves[i].opening_name,
                                opening_book_hit=stage1_moves[i].opening_book_hit,
                                book_moves=stage1_moves[i].book_moves,
                            )
                            if updated_move.explanation_source == "llm":
                                llm_calls_made += 1
                            current_move = updated_move

                        final_moves.append(current_move)
                        move_dict = current_move.model_dump() if hasattr(current_move, "model_dump") else current_move.dict()
                        yield f"data: {json.dumps(move_dict)}\n\n"

                # 6. Final event: game summary
                summary = generate_game_summary(final_moves, opening_name=game_opening_name, opening_eco=game_opening_eco)
                summary_dict = summary.model_dump() if hasattr(summary, "model_dump") else summary.dict()
                yield f"data: {json.dumps({'event': 'done', 'summary': summary_dict})}\n\n"

        except Exception as exc:
            logger.error("Error during streaming game analysis: %s", exc, exc_info=True)
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        finally:
            gc.collect()

    return StreamingResponse(event_generator(), media_type="text/event-stream")
