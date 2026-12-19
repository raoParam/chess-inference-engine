"""Analysis API routes for the Chess Inference Engine.

Architecture:
- All engine calculations (Stockfish Lite single-threaded wasm) execute client-side in the browser.
- This backend receives client evaluations, performs deterministic fact extraction (PositionDelta),
  matches tactical & development concepts, classifies moves (BRILLIANT, GREAT, BEST, etc.),
  builds step-by-step causal chains, and generates high-quality LLM explanations.
- Zero local Stockfish binary, zero in-process Python search engine, zero third-party Lichess calls.
- Ultra-fast response time (<10ms for game inference + LLM streaming/call).
"""

from collections import Counter
from dataclasses import asdict
import logging
import time
from typing import Dict, List, Optional
import uuid

import chess
from fastapi import APIRouter, HTTPException, Request, status

from backend.config import EXPLAIN_MAX_PER_HOUR, MATE_EVAL_MAX
from backend.engine.opening_book import (
    OpeningBookEntry,
    classify_game_opening_sequence,
    is_book_move_sequence,
    lookup_opening,
)
from backend.engine.position_delta import compute_position_delta
from backend.engine.position_parser import apply_move, parse_fen, parse_pgn, pv_to_san
from backend.explanation.llm_generator import build_llm_prompt, get_explanation
from backend.explanation.refutation import refutation_facts
from backend.explanation.template_generator import generate_explanation
from backend.inference.causal_chain import build_reasoning_chain
from backend.inference.classifier import (
    missed_opportunity,
    move_expected_points,
    classify_move,
    get_best_move_explanation,
)
from backend.inference.concept_matcher import match_concepts
from backend.models import (
    AnalysisEvidenceSchema,
    AnalyzeGameEvalsRequest,
    AnalyzeGameRequest,
    AnalyzeMoveRequest,
    ClientPositionEval,
    ConceptMatchSchema,
    EngineCandidateLineSchema,
    ExplainEvidenceRequest,
    ExplainMoveRequest,
    ExplanationResponseSchema,
    GameAnalysisResponse,
    GameAnalysisSummarySchema,
    MoveAnalysisEvidenceRequest,
    MoveAnalysisSchema,
    MoveEvidenceSchema,
    MoveExplanationItemSchema,
    PositionDeltaSchema,
    PositionEvalEvidenceSchema,
    StockfishResult,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analyze", tags=["analyze"])

_EXPLAIN_RATE_LIMIT: Dict[str, List[float]] = {}
_EXPLAIN_CACHE: Dict[tuple, MoveAnalysisSchema] = {}


def evidence_eval_to_stockfish_result(
    pos: Optional[PositionEvalEvidenceSchema],
    board: chess.Board,
) -> StockfishResult:
    """Converts a PositionEvalEvidenceSchema into a normalized StockfishResult."""
    if pos is None:
        if board.is_checkmate():
            eval_val = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
            mate_in = 0
        elif board.is_stalemate() or board.is_insufficient_material():
            eval_val = 0.0
            mate_in = None
        else:
            eval_val = 0.0
            mate_in = None
        return StockfishResult(eval=eval_val, best_move="", pv=[], depth=0, mate_in=mate_in)

    best_uci = pos.best_move_uci.strip() if pos.best_move_uci else ""
    if not best_uci and pos.pv:
        best_uci = pos.pv[0].strip()

    best_move_san = pos.best_move_san or ""
    if not best_move_san and best_uci:
        try:
            move_obj = chess.Move.from_uci(best_uci)
            best_move_san = board.san(move_obj)
        except Exception:
            best_move_san = best_uci

    # Evaluation in pawns from White's perspective
    if pos.mate_in is not None and pos.mate_in != 0:
        mate_in = pos.mate_in
        dist = min(99, abs(pos.mate_in))
        sign = 1.0 if pos.mate_in > 0 else -1.0
        eval_val = sign * (MATE_EVAL_MAX - dist)
    elif board.is_checkmate():
        mate_in = 0
        eval_val = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
    elif board.is_stalemate() or board.is_insufficient_material():
        mate_in = None
        eval_val = 0.0
    else:
        mate_in = None
        eval_val = round((pos.score_cp if pos.score_cp is not None else 0) / 100.0, 2)

    alt_evals: List[float] = []
    candidate_evals: Dict[str, float] = {}
    if pos.alt_lines:
        for line in pos.alt_lines:
            if line.depth < pos.depth - 1:
                continue
            if line.mate_in is not None and line.mate_in != 0:
                alt_dist = min(99, abs(line.mate_in))
                alt_sign = 1.0 if line.mate_in > 0 else -1.0
                alt_val = alt_sign * (MATE_EVAL_MAX - alt_dist)
            else:
                alt_val = round((line.score_cp if line.score_cp is not None else 0) / 100.0, 2)
            alt_evals.append(alt_val)
            if line.best_move_uci:
                candidate_evals[line.best_move_uci] = alt_val

    played = pos.played_line
    if played and played.depth >= pos.depth - 1 and played.best_move_uci:
        if played.mate_in is not None and played.mate_in != 0:
            score = (1 if played.mate_in > 0 else -1) * (MATE_EVAL_MAX - min(99, abs(played.mate_in)))
        elif played.score_cp is not None:
            score = played.score_cp / 100.0
        else:
            score = None
        if score is not None:
            try:
                candidate = chess.Move.from_uci(played.best_move_uci)
                if candidate in board.legal_moves:
                    candidate_evals[played.best_move_uci] = score
            except ValueError:
                pass

    return StockfishResult(
        eval=eval_val,
        best_move=best_move_san,
        pv=list(pos.pv),
        depth=pos.depth,
        mate_in=mate_in,
        alt_evals=alt_evals,
        candidate_evals=candidate_evals,
    )


def client_eval_to_stockfish_result(
    pos: Optional[ClientPositionEval],
    board: chess.Board,
) -> StockfishResult:
    """Converts a client-provided position evaluation into a normalized StockfishResult."""
    if pos is None:
        if board.is_checkmate():
            eval_val = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
            mate_in = 0
        elif board.is_stalemate() or board.is_insufficient_material():
            eval_val = 0.0
            mate_in = None
        else:
            eval_val = 0.0
            mate_in = None
        return StockfishResult(eval=eval_val, best_move="", pv=[], depth=0, mate_in=mate_in)

    best_uci = pos.best_move.strip() if pos.best_move else ""
    if not best_uci and pos.pv:
        best_uci = pos.pv[0].strip()

    best_move_san = ""
    if best_uci:
        try:
            move_obj = chess.Move.from_uci(best_uci)
            best_move_san = board.san(move_obj)
        except Exception:
            best_move_san = best_uci

    # Evaluation in pawns from White's perspective
    if pos.mate is not None and pos.mate != 0:
        mate_in = pos.mate
        dist = min(99, abs(pos.mate))
        sign = 1.0 if pos.mate > 0 else -1.0
        eval_val = sign * (MATE_EVAL_MAX - dist)
    elif board.is_checkmate():
        mate_in = 0
        eval_val = -MATE_EVAL_MAX if board.turn == chess.WHITE else MATE_EVAL_MAX
    elif board.is_stalemate() or board.is_insufficient_material():
        mate_in = None
        eval_val = 0.0
    else:
        mate_in = None
        eval_val = round((pos.cp if pos.cp is not None else 0) / 100.0, 2)

    alt_evals: List[float] = []
    candidate_evals: Dict[str, float] = {}
    if pos.lines and len(pos.lines) > 1:
        for line in pos.lines[1:]:
            if line.depth < pos.depth - 1:
                continue
            if line.mate is not None and line.mate != 0:
                alt_dist = min(99, abs(line.mate))
                alt_sign = 1.0 if line.mate > 0 else -1.0
                alt_val = alt_sign * (MATE_EVAL_MAX - alt_dist)
            else:
                alt_val = round((line.cp if line.cp is not None else 0) / 100.0, 2)
            alt_evals.append(alt_val)
            if line.pv:
                candidate_evals[line.pv[0]] = alt_val

    return StockfishResult(
        eval=eval_val,
        best_move=best_move_san,
        pv=list(pos.pv),
        depth=pos.depth,
        mate_in=mate_in,
        alt_evals=alt_evals,
        candidate_evals=candidate_evals,
    )


def execute_move_analysis_pipeline(
    fen_before: str,
    move_input: str,
    use_llm: bool = False,
    api_key: Optional[str] = None,
    user_provider: Optional[str] = "gemini",
    sf_before: Optional[StockfishResult] = None,
    sf_after: Optional[StockfishResult] = None,
    analysis_stage: int = 1,
    opening_name: Optional[str] = None,
    opening_book_hit: bool = False,
    book_moves: Optional[List[str]] = None,
    eval_source: str = "client",
    llm_for_book: bool = False,
    classification_override: Optional[str] = None,
    is_recapture: bool = False,
    player_level: Optional[str] = None,
    rate_limited: bool = False,
    player_rating: Optional[int] = None,
    previous_move: Optional[MoveAnalysisSchema] = None,
) -> MoveAnalysisSchema:
    """Executes the full inferential coaching pipeline for a single move."""
    try:
        board_before = parse_fen(fen_before)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid FEN position: {ve}",
        ) from ve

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

    # 1. Facts Layer (PositionDelta)
    delta = compute_position_delta(fen_before, move_uci)

    # 2. Evaluations fallback if not passed
    board_after = parse_fen(fen_after)
    if sf_before is None:
        sf_before = client_eval_to_stockfish_result(None, board_before)
    if sf_after is None:
        sf_after = client_eval_to_stockfish_result(None, board_after)

    actual_depth = min(sf_before.depth, sf_after.depth) if (sf_before.depth and sf_after.depth) else 0

    raw_eval_delta = sf_after.eval - sf_before.eval
    eval_delta = raw_eval_delta if delta.color == "white" else -raw_eval_delta

    mover_is_white = (delta.color == "white")
    ep_before, ep_after = move_expected_points(delta, sf_before, sf_after, player_rating)
    ep_loss = max(0.0, ep_before - ep_after)

    # 3. Inference Layer (Concepts)
    concepts = match_concepts(delta, sf_after, fen_before=fen_before)

    # 4. Classification Layer
    if opening_book_hit:
        classification = "BOOK"
        reasoning_chain = [
            f"Move matches standard chess opening theory in the {opening_name}." if opening_name else "Move matches known opening theory.",
            "Development and central control are preserved according to classical principles.",
        ]
        best_move_explanation = "This is a recognized theoretical opening move."
    else:
        classification, _ = classify_move(
            delta,
            concepts,
            sf_before,
            sf_after,
            fen_before=fen_before,
            is_recapture=is_recapture,
            player_rating=player_rating,
            player_level=player_level or "intermediate",
        )
        if previous_move and missed_opportunity(
            classification, sf_before.eval, sf_after.eval, ep_loss,
            previous_move.ep_loss, mover_is_white, player_rating
        ):
            classification = "MISS"
        if classification_override:
            classification = classification_override
        cause = refutation_facts(fen_before, move_uci, sf_after.pv, sf_before.pv)
        reasoning_chain = build_reasoning_chain(
            delta,
            concepts,
            classification,
            sf_before,
            sf_after,
            eval_delta,
            fen_before=fen_before,
            cause_facts=cause,
        )
        best_move_explanation = get_best_move_explanation(
            sf_before.best_move,
            concepts_on_best=concepts if sf_before.best_move == move_san else None,
            fen_before=fen_before,
        )

    if classification_override:
        classification = classification_override

    # 5. Explanation Layer
    explanation: Optional[str] = None
    lesson: Optional[str] = None
    source = "template"

    if opening_book_hit and not (use_llm and llm_for_book):
        op_title = opening_name or "standard opening"
        explanation = f"Theoretical book move in the {op_title}. Follows established opening preparation and central piece mobilization."
        lesson = "Playing recognized opening moves ensures efficient piece development and solid king safety."
        source = "book"
    else:
        cause = refutation_facts(fen_before, move_uci, sf_after.pv, sf_before.pv)
        if use_llm:
            prompt = build_llm_prompt(
                delta=delta,
                concepts=concepts,
                stockfish_before=sf_before,
                stockfish_after=sf_after,
                classification=classification,
                fen_before=fen_before,
                opening_name=opening_name if opening_book_hit else None,
                book_moves=book_moves if opening_book_hit else None,
                cause_facts=cause,
            )
            llm_result = get_explanation(
                prompt=prompt,
                api_key=api_key,
                user_provider=user_provider,
            )
            if llm_result:
                if isinstance(llm_result, dict):
                    explanation = llm_result.get("explanation")
                    lesson = llm_result.get("lesson")
                elif isinstance(llm_result, str):
                    if "Lesson:" in llm_result:
                        parts = llm_result.split("Lesson:", 1)
                        explanation = parts[0].strip()
                        lesson = parts[1].strip()
                    else:
                        explanation = llm_result.strip()
                        lesson = "Evaluate candidate moves carefully before committing."
                source = "llm"

        if not explanation:
            explanation, lesson = generate_explanation(
                concepts=concepts,
                delta=delta,
                stockfish=sf_after,
                classification=classification,
                eval_delta=eval_delta,
                stockfish_before=sf_before,
                player_level=player_level,
                fen_before=fen_before,
                cause_facts=cause,
            )
            source = "template"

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

    computed_eval_source = eval_source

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
        rate_limited=rate_limited,
        analysis_stage=analysis_stage,
        analysis_depth=actual_depth,
        analysis_degraded=False,
        opening_name=opening_name,
        opening_book_hit=opening_book_hit,
        book_moves=book_moves or [],
        eval_source=computed_eval_source,
        ep_loss=round(ep_loss, 4),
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

    key_moments = sorted(
        [m for m in moves if not m.opening_book_hit],
        key=lambda m: abs(m.eval_delta),
        reverse=True,
    )[:3] if moves else []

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


@router.post("/move", response_model=MoveAnalysisSchema)
def analyze_move(request: AnalyzeMoveRequest) -> MoveAnalysisSchema:
    """Analyzes a single chess move using client-provided evaluation facts."""
    try:
        board_before = parse_fen(request.fen_before)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid FEN position: {ve}",
        ) from ve

    try:
        fen_after = apply_move(request.fen_before, request.move)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Illegal or invalid move '{request.move}': {ve}",
        ) from ve
    board_after = parse_fen(fen_after)

    if request.eval_before:
        try:
            client_board_before = parse_fen(request.eval_before.fen)
            if client_board_before.epd() != board_before.epd():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="position mismatch",
                )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="position mismatch",
            )

    if request.eval_after:
        try:
            client_board_after = parse_fen(request.eval_after.fen)
            if client_board_after.epd() != board_after.epd():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="position mismatch",
                )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="position mismatch",
            )

    book_entry = lookup_opening(request.fen_before)
    is_book = False
    op_name = None
    book_moves = []
    if book_entry:
        op_name = book_entry.name
        book_moves = book_entry.moves
        clean = request.move.strip()
        if clean in book_entry.moves:
            is_book = True

    sf_before = client_eval_to_stockfish_result(request.eval_before, board_before)
    sf_after = client_eval_to_stockfish_result(request.eval_after, board_after)
    stage = 2 if (request.eval_before and request.eval_before.stage == 2 and request.eval_after and request.eval_after.stage == 2) else 1

    return execute_move_analysis_pipeline(
        fen_before=request.fen_before,
        move_input=request.move,
        use_llm=request.use_llm,
        api_key=request.api_key,
        user_provider=request.user_provider,
        sf_before=sf_before,
        sf_after=sf_after,
        analysis_stage=stage,
        eval_source="client" if (request.eval_before or request.eval_after) else ("book" if is_book else "client"),
        opening_name=op_name,
        opening_book_hit=is_book,
        book_moves=book_moves,
    )


def _analyze_game_internal(
    pgn: str,
    positions: Optional[List[ClientPositionEval]] = None,
    player_level: Optional[str] = None,
    allow_book_only: bool = False,
) -> GameAnalysisResponse:
    if not allow_book_only and (positions is None or len(positions) == 0):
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

    if positions is not None:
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
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"position mismatch at {i}",
                )

    uci_moves = [m["uci"] for m in moves_data]
    opening_classifications = classify_game_opening_sequence(uci_moves)
    game_opening_name: Optional[str] = None
    game_opening_eco: Optional[str] = None

    for oc in opening_classifications:
        if oc.opening_name:
            game_opening_name = oc.opening_name
        if oc.eco:
            game_opening_eco = oc.eco

    results: List[StockfishResult] = []
    for i, fen in enumerate(expected_fens):
        board = chess.Board(fen)
        pos = positions[i] if positions is not None else None
        results.append(client_eval_to_stockfish_result(pos, board))

    final_moves: List[MoveAnalysisSchema] = []
    for i, move_info in enumerate(moves_data):
        oc = opening_classifications[i] if i < len(opening_classifications) else None
        is_book = oc.is_book if oc else False
        op_name = oc.opening_name if oc else None
        book_moves = oc.book_continuations if oc else []

        stage = 1
        if positions is not None:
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

        move_analysis = execute_move_analysis_pipeline(
            fen_before=move_info["fen_before"],
            move_input=move_info["san"],
            use_llm=False,
            sf_before=results[i],
            sf_after=results[i + 1],
            analysis_stage=stage,
            eval_source="client" if positions is not None else ("book" if is_book else "client"),
            opening_name=op_name,
            opening_book_hit=is_book,
            book_moves=book_moves,
            is_recapture=is_recap,
            previous_move=final_moves[-1] if final_moves else None,
        )
        final_moves.append(move_analysis)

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


@router.post("/game/evals", response_model=GameAnalysisResponse)
def analyze_game_with_client_evals(request: AnalyzeGameEvalsRequest) -> GameAnalysisResponse:
    """Analyzes a game using full sequence of evaluations computed by client browser engine."""
    if len(request.positions) > 800:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="positions list exceeds max limit of 800",
        )
    return _analyze_game_internal(request.pgn, request.positions)


@router.post("/game", response_model=GameAnalysisResponse)
def analyze_game(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Analyzes a complete chess game. Requires client-provided evaluations."""
    return _analyze_game_internal(request.pgn, request.positions)


@router.post("/fast", response_model=GameAnalysisResponse)
def analyze_game_fast(request: AnalyzeGameRequest) -> GameAnalysisResponse:
    """Instant preview pass parsing PGN and tagging opening book moves (<5ms)."""
    return _analyze_game_internal(request.pgn, request.positions, allow_book_only=True)


@router.post("/explain", response_model=MoveAnalysisSchema)
def explain_move(request: ExplainMoveRequest, raw_req: Request) -> MoveAnalysisSchema:
    """Generates an on-demand LLM explanation for a move using client facts."""
    client_ip = (
        raw_req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (raw_req.client.host if raw_req.client else "unknown")
    )

    now = time.time()
    hour_ago = now - 3600.0
    history = [t for t in _EXPLAIN_RATE_LIMIT.get(client_ip, []) if t > hour_ago]
    is_rate_limited = False
    if len(history) >= EXPLAIN_MAX_PER_HOUR:
        is_rate_limited = True
    else:
        history.append(now)
        _EXPLAIN_RATE_LIMIT[client_ip] = history

    cache_key = (
        request.fen_before,
        request.move,
        request.eval_before,
        request.eval_after,
        request.best_move,
        tuple(request.pv),
        request.classification_override,
    )
    if not is_rate_limited and cache_key in _EXPLAIN_CACHE:
        return _EXPLAIN_CACHE[cache_key]

    eval_b = request.eval_before if request.eval_before is not None else 0.0
    eval_a = request.eval_after if request.eval_after is not None else 0.0
    sf_before = StockfishResult(
        eval=eval_b,
        best_move=request.best_move or "",
        pv=request.pv or [],
        depth=request.analysis_depth,
        mate_in=None,
    )
    sf_after = StockfishResult(
        eval=eval_a,
        best_move="",
        pv=[],
        depth=request.analysis_depth,
        mate_in=None,
    )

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

    result = execute_move_analysis_pipeline(
        fen_before=request.fen_before,
        move_input=request.move,
        use_llm=not is_rate_limited,
        api_key=request.api_key,
        user_provider=request.user_provider,
        sf_before=sf_before,
        sf_after=sf_after,
        opening_name=op_name,
        opening_book_hit=is_book,
        book_moves=rec_moves,
        llm_for_book=True,
        classification_override=request.classification_override,
        rate_limited=is_rate_limited,
    )

    if result.explanation_source == "llm" and not is_rate_limited:
        _EXPLAIN_CACHE[cache_key] = result

    return result


# ==========================================
# Canonical Versioned Evidence Endpoints (v1.0)
# ==========================================

@router.post("/evidence/game", response_model=ExplanationResponseSchema)
def analyze_game_evidence(evidence: AnalysisEvidenceSchema) -> ExplanationResponseSchema:
    """Analyzes a complete game using structured client engine evidence report."""
    if not evidence.moves:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Evidence must contain at least one move.",
        )

    # 1. Opening book detection via sequential Lichess trie traversal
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

    # 2. Sequential move analysis
    analysis_items: List[MoveExplanationItemSchema] = []
    moves_for_summary: List[MoveAnalysisSchema] = []

    for i, m in enumerate(evidence.moves):
        # Validate FEN & move with python-chess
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
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid FEN after at move index {i}",
            )

        sf_before = evidence_eval_to_stockfish_result(m.eval_before, board_b)
        sf_after = evidence_eval_to_stockfish_result(m.eval_after, board_a)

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

        move_analysis = execute_move_analysis_pipeline(
            fen_before=m.fen_before,
            move_input=m.san,
            use_llm=False,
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
        moves_for_summary.append(move_analysis)


    for i, (m, res) in enumerate(zip(evidence.moves, moves_for_summary)):
        best_uci = m.eval_before.best_move_uci or ""
        if not best_uci and m.eval_before.pv:
            best_uci = m.eval_before.pv[0]

        item = MoveExplanationItemSchema(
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
        analysis_items.append(item)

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
    sf_before = evidence_eval_to_stockfish_result(m.eval_before, board_b)
    sf_after = evidence_eval_to_stockfish_result(m.eval_after, board_a)

    is_book = False
    op_name = None
    book_moves: List[str] = []

    if m.history_uci is not None:
        full_seq = list(m.history_uci) + [m.uci]
        op_seq = classify_game_opening_sequence(full_seq)
        if op_seq:
            curr_op = op_seq[-1]
            is_book = curr_op.is_book
            op_name = curr_op.opening_name
            book_moves = curr_op.book_continuations
    elif m.index == 0:
        op_seq = classify_game_opening_sequence([m.uci])
        if op_seq:
            curr_op = op_seq[-1]
            is_book = curr_op.is_book
            op_name = curr_op.opening_name
            book_moves = curr_op.book_continuations
    else:
        book_entry = lookup_opening(m.fen_before)
        if book_entry:
            op_name = book_entry.name
            book_moves = book_entry.moves
            if m.san in book_entry.moves or m.uci in book_entry.moves:
                is_book = True

    res = execute_move_analysis_pipeline(
        fen_before=m.fen_before,
        move_input=m.san,
        use_llm=request.use_llm,
        api_key=request.api_key,
        user_provider=request.user_provider,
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
    """Produces contextual coaching for a move, falling back gracefully to deterministic templates on rate limit or LLM failure."""
    m = request.move_evidence
    client_ip = (
        raw_req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (raw_req.client.host if raw_req.client else "unknown")
    )

    now = time.time()
    hour_ago = now - 3600.0
    history = [t for t in _EXPLAIN_RATE_LIMIT.get(client_ip, []) if t > hour_ago]
    is_rate_limited = False
    if len(history) >= EXPLAIN_MAX_PER_HOUR:
        is_rate_limited = True
    else:
        history.append(now)
        _EXPLAIN_RATE_LIMIT[client_ip] = history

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
    sf_before = evidence_eval_to_stockfish_result(m.eval_before, board_b)
    sf_after = evidence_eval_to_stockfish_result(m.eval_after, board_a)

    is_book = False
    op_name = None
    book_moves: List[str] = []

    if m.history_uci is not None:
        full_seq = list(m.history_uci) + [m.uci]
        op_seq = classify_game_opening_sequence(full_seq)
        if op_seq:
            curr_op = op_seq[-1]
            is_book = curr_op.is_book
            op_name = curr_op.opening_name
            book_moves = curr_op.book_continuations
    elif m.index == 0:
        op_seq = classify_game_opening_sequence([m.uci])
        if op_seq:
            curr_op = op_seq[-1]
            is_book = curr_op.is_book
            op_name = curr_op.opening_name
            book_moves = curr_op.book_continuations
    else:
        book_entry = lookup_opening(m.fen_before)
        if book_entry:
            op_name = book_entry.name
            book_moves = book_entry.moves
            if m.san in book_entry.moves or m.uci in book_entry.moves:
                is_book = True

    best_uci = m.eval_before.best_move_uci or (m.eval_before.pv[0] if m.eval_before.pv else "")

    cache_key = (
        m.fen_before,
        m.san,
        sf_before.eval,
        sf_after.eval,
        sf_before.best_move,
        tuple(sf_before.pv),
        request.classification_override,
        m.player_rating,
    )

    if not is_rate_limited and cache_key in _EXPLAIN_CACHE:
        cached_res = _EXPLAIN_CACHE[cache_key]
        return MoveExplanationItemSchema(
            index=m.index,
            san=cached_res.move_san,
            uci=cached_res.move_uci,
            fen_before=m.fen_before,
            fen_after=m.fen_after,
            classification=cached_res.classification,
            classification_reason=cached_res.best_move_explanation,
            eval_before=cached_res.eval_before,
            eval_after=cached_res.eval_after,
            eval_delta=cached_res.eval_delta,
            ep_loss=cached_res.ep_loss,
            best_move=cached_res.best_move,
            best_move_uci=best_uci,
            continuation_san=cached_res.continuation_san,
            position_delta=cached_res.position_delta,
            concepts_matched=cached_res.concepts_matched,
            reasoning_chain=cached_res.reasoning_chain,
            explanation=cached_res.explanation,
            lesson=cached_res.lesson,
            explanation_source=cached_res.explanation_source,
            rate_limited=False,
        )

    res = execute_move_analysis_pipeline(
        fen_before=m.fen_before,
        move_input=m.san,
        use_llm=not is_rate_limited,
        api_key=request.api_key,
        user_provider=request.user_provider,
        sf_before=sf_before,
        sf_after=sf_after,
        analysis_stage=m.stage,
        eval_source="client",
        opening_name=op_name,
        opening_book_hit=is_book,
        book_moves=book_moves,
        llm_for_book=True,
        classification_override=request.classification_override,
        rate_limited=is_rate_limited,
        player_rating=m.player_rating,
        player_level=request.player_level,
    )

    if res.explanation_source == "llm" and not is_rate_limited:
        _EXPLAIN_CACHE[cache_key] = res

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
        rate_limited=is_rate_limited,
    )
