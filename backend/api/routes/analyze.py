"""Analysis endpoints for single move and full game chess inference.

Layer: Layer 5 — API Layer
Responsibility: Accepts PGN/FEN requests, coordinates pipeline across layers 1-4,
and returns structured MoveAnalysis / GameAnalysis responses.
"""

from collections import Counter
from dataclasses import asdict
import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException, status

from backend.config import STOCKFISH_DEPTH
from backend.engine.position_delta import compute_position_delta
from backend.engine.position_parser import apply_move, parse_fen, parse_pgn
from backend.engine.stockfish_client import analyze
from backend.explanation.llm_generator import generate_with_llm
from backend.explanation.template_generator import generate_explanation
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
)

router = APIRouter(prefix="/analyze", tags=["analyze"])


def execute_move_analysis_pipeline(
    fen_before: str,
    move_input: str,
    player_level: str = "intermediate",
    use_llm: bool = False,
    api_key: Optional[str] = None,
    depth: int = STOCKFISH_DEPTH,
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

    # 4. Engine Analysis (Stockfish)
    try:
        sf_before = analyze(fen_before, depth=depth)
        sf_after = analyze(fen_after, depth=depth)
    except FileNotFoundError as fnfe:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stockfish chess engine binary is not configured or unavailable on the server.",
        ) from fnfe

    raw_eval_delta = sf_after.eval - sf_before.eval
    eval_delta = raw_eval_delta if delta.color == "white" else -raw_eval_delta

    # 5. Layer 2 — Inference (ConceptMatcher)
    concepts = match_concepts(delta, sf_after)

    # 6. Layer 3 — Classification (Classifier & Causal Chain)
    classification, _ = classify_move(delta, concepts, sf_before, sf_after)
    reasoning_chain = build_reasoning_chain(
        delta, concepts, classification, sf_before, sf_after
    )
    best_move_explanation = get_best_move_explanation(sf_before.best_move, [])

    # 7. Layer 4 — Explanation (LLM with deterministic Template fallback)
    explanation: Optional[str] = None
    lesson: Optional[str] = None
    source = "template"

    if use_llm and api_key:
        llm_result = generate_with_llm(
            delta=delta,
            concepts=concepts,
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification=classification,
            player_level=player_level,
            api_key=api_key,
        )
        if llm_result:
            explanation, lesson = llm_result
            source = "llm"

    if not explanation or not lesson:
        explanation, lesson = generate_explanation(
            concepts=concepts,
            delta=delta,
            stockfish=sf_after,
            player_level=player_level,
            classification=classification,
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
    )


@router.post("/move", response_model=MoveAnalysisSchema)
def analyze_move(request: AnalyzeMoveRequest) -> MoveAnalysisSchema:
    """Analyzes a single chess move and returns complete inferential explanation."""
    return execute_move_analysis_pipeline(
        fen_before=request.fen_before,
        move_input=request.move,
        player_level=request.player_level,
        use_llm=request.use_llm,
        api_key=request.api_key,
        depth=STOCKFISH_DEPTH,
    )


def generate_game_summary(moves: List[MoveAnalysisSchema]) -> GameAnalysisSummarySchema:
    """Generates an aggregated game review summary with recurring tactical weaknesses."""
    total_blunders = sum(1 for m in moves if m.classification == "BLUNDER")
    total_mistakes = sum(1 for m in moves if m.classification == "MISTAKE")
    total_inaccuracies = sum(1 for m in moves if m.classification == "INACCURACY")

    # Top 3 key moments by magnitude of evaluation delta
    key_moments = sorted(
        moves,
        key=lambda m: abs(m.eval_delta),
        reverse=True,
    )[:3]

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
    )


@router.post("/game", response_model=GameAnalysisResponse)
def analyze_game(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Analyzes a complete chess game from PGN and produces game-level review."""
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

    analyzed_moves: List[MoveAnalysisSchema] = []
    llm_calls_made = 0

    # Analyze each move sequentially (using depth=15 for performance)
    for move_info in moves_data:
        # Rate limit LLM calls per game
        allow_llm = request.use_llm and (llm_calls_made < 3)

        move_analysis = execute_move_analysis_pipeline(
            fen_before=move_info["fen_before"],
            move_input=move_info["san"],
            player_level=request.player_level,
            use_llm=allow_llm,
            api_key=request.api_key,
            depth=15,
        )

        if move_analysis.explanation_source == "llm":
            llm_calls_made += 1

        analyzed_moves.append(move_analysis)

    summary = generate_game_summary(analyzed_moves)

    return GameAnalysisResponse(
        game_id=uuid.uuid4().hex[:8],
        moves=analyzed_moves,
        summary=summary,
    )

