"""Client-evaluation classification and on-demand verified chess explanations."""

import logging
import time
from typing import Dict, List, Optional
import uuid

import chess
from fastapi import APIRouter, HTTPException, Request, status

from backend.config import EXPLAIN_MAX_PER_HOUR, MATE_EVAL_MAX
from backend.engine.opening_book import (
    classify_game_opening_sequence,
    lookup_opening,
)
from backend.engine.position_delta import extract_piece_movement
from backend.engine.position_parser import parse_fen, parse_pgn, pv_to_san
from backend.evidence.adapter import from_legacy_request, from_move_evidence
from backend.evidence.judge import build_story
from backend.evidence.debug import build_debug, redact_debug
from backend.evidence.knowledge import finding_id
from backend.evidence.types import EvidencePack, Line, MotifEvidence
from backend.explanation.compose import _cache as _EXPLAIN_CACHE, compose_from_story, explain_story
from backend.evidence.verify import verify_pack
from backend.explanation.llm_generator import get_explanation
from backend.inference.classifier import (
    missed_opportunity,
    classify_with_loss,
)
from backend.models import (
    AnalysisEvidenceSchema,
    AnalyzeGameEvalsRequest,
    AnalyzeGameRequest,
    ClientLine,
    ClientPositionEval,
    ConceptMatchSchema,
    ExplainEvidenceRequest,
    ExplainMoveRequest,
    ExplanationResponseSchema,
    GameAnalysisResponse,
    GameAnalysisSummarySchema,
    MoveAnalysisEvidenceRequest,
    MoveAnalysisSchema,
    MoveExplanationItemSchema,
    PositionDeltaSchema,
    PositionEvalEvidenceSchema,
    StockfishResult,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analyze", tags=["analyze"])

_EXPLAIN_RATE_LIMIT: Dict[str, List[float]] = {}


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
            if line.mate_in is not None and line.mate_in != 0:
                alt_dist = min(99, abs(line.mate_in))
                alt_sign = 1.0 if line.mate_in > 0 else -1.0
                alt_val = alt_sign * (MATE_EVAL_MAX - alt_dist)
            else:
                alt_val = round((line.score_cp if line.score_cp is not None else 0) / 100.0, 2)
            if line.depth >= pos.depth - 1:
                alt_evals.append(alt_val)
            if line.best_move_uci:
                candidate_evals[line.best_move_uci] = alt_val

    played = pos.played_line
    if played and played.best_move_uci:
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
            if line.mate is not None and line.mate != 0:
                alt_dist = min(99, abs(line.mate))
                alt_sign = 1.0 if line.mate > 0 else -1.0
                alt_val = alt_sign * (MATE_EVAL_MAX - alt_dist)
            else:
                alt_val = round((line.cp if line.cp is not None else 0) / 100.0, 2)
            if line.depth >= pos.depth - 1:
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


def _move_identity(before: chess.Board, move: chess.Move, after: chess.Board) -> PositionDeltaSchema:
    """Only movement facts needed for classification and the board UI."""
    return PositionDeltaSchema(
        move_uci=move.uci(), move_san=before.san(move),
        **extract_piece_movement(before, move, after),
        is_check=after.is_check(), is_checkmate=after.is_checkmate(),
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
    """Classify a submitted move without generating any coaching text."""
    try:
        board_before = parse_fen(fen_before)
        move = board_before.parse_san(move_input)
        if move not in board_before.legal_moves:
            raise ValueError("Illegal move")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid position or move: {exc}") from exc
    board_after = board_before.copy(stack=False)
    board_after.push(move)
    delta = _move_identity(board_before, move, board_after)
    sf_before = sf_before or client_eval_to_stockfish_result(None, board_before)
    sf_after = sf_after or client_eval_to_stockfish_result(None, board_after)
    white = board_before.turn == chess.WHITE
    classification, _, ep_loss = classify_with_loss(
        delta, sf_before, sf_after, fen_before=fen_before, is_recapture=is_recapture,
        player_rating=player_rating, player_level=player_level or "intermediate", opening_book_hit=opening_book_hit,
    )
    if previous_move and missed_opportunity(
        classification, sf_before.eval, sf_after.eval, ep_loss, previous_move.ep_loss, white, player_rating
    ):
        classification = "MISS"
    return MoveAnalysisSchema(
        move_san=delta.move_san, move_uci=delta.move_uci, classification=classification,
        eval_before=sf_before.eval, eval_after=sf_after.eval,
        eval_delta=(sf_after.eval - sf_before.eval) * (1 if white else -1),
        best_move=sf_before.best_move, best_move_explanation="",
        continuation=sf_before.pv,
        continuation_san=pv_to_san(fen_before, sf_before.pv, max_moves=8) if sf_before.pv else "",
        position_delta=delta, concepts_matched=[], reasoning_chain=[],
        explanation="", lesson="", explanation_source="",
        analysis_stage=analysis_stage,
        analysis_depth=min(sf_before.depth, sf_after.depth) if sf_before.depth and sf_after.depth else 0,
        opening_name=opening_name, opening_book_hit=opening_book_hit,
        book_moves=book_moves or [], eval_source=eval_source, ep_loss=round(ep_loss, 4),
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

    key_moments = sorted(
        [m for m in moves if not m.opening_book_hit],
        key=lambda m: abs(m.eval_delta),
        reverse=True,
    )[:3] if moves else []

    return GameAnalysisSummarySchema(
        total_blunders=total_blunders,
        total_mistakes=total_mistakes,
        total_inaccuracies=total_inaccuracies,
        key_moments=key_moments,
        recurring_weaknesses=[],
        opening_name=opening_name,
        opening_eco=opening_eco,
    )


def _analyze_game_internal(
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

        move_analysis = classify_client_move(
            fen_before=move_info["fen_before"],
            move_input=move_info["san"],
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


def _explanation_rate_limited(raw_req: Request) -> bool:
    client_ip = (
        raw_req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (raw_req.client.host if raw_req.client else "unknown")
    )
    now = time.time()
    history = [timestamp for timestamp in _EXPLAIN_RATE_LIMIT.get(client_ip, []) if timestamp > now - 3600]
    limited = len(history) >= EXPLAIN_MAX_PER_HOUR
    if not limited:
        history.append(now)
    _EXPLAIN_RATE_LIMIT[client_ip] = history
    return limited


def _explain_verified(pack: EvidencePack, *, stage: int, rate_limited: bool,
                      api_key: str | None, user_provider: str | None,
                      classification_override: str | None, index: int | None = None, debug: bool = False) -> MoveAnalysisSchema:
    """Single verified explanation path, with compatibility fields for both clients."""
    verified = verify_pack(pack)
    pack = verified.pack
    before = chess.Board(pack.fen_before)
    move = chess.Move.from_uci(pack.move_uci)
    san = before.san(move)
    after = before.copy(stack=False)
    after.push(move)
    sf_before = _verified_position_result(before, pack.before_lines, pack.depth_reached)
    sf_after = _verified_position_result(after, pack.after_lines, pack.depth_reached)
    delta = _move_identity(before, move, after)
    opening_name = None
    book_moves = []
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
    if classification_override and classification_override.upper() != story.classification:
        verified.warnings.append("classification_mismatch")
        story.notes.append("classification_mismatch")
    if trace is not None:
        trace["classification"] = {"frontend": classification_override, "backend": story.classification, "ep_loss": story.ep_loss}
    if trace is not None:
        from dataclasses import asdict
        trace["story"] = asdict(story)
    explanation, source = explain_story(story, pack.player_level, use_llm=not rate_limited,
                                        user_api_key=api_key, user_provider=user_provider,
                                        provider=get_explanation, trace=trace)
    findings = [item for item in [story.main, *story.support] if item is not None]
    concepts = [ConceptMatchSchema(concept_id=finding_id(item), confidence="high" if isinstance(item, MotifEvidence) else "medium",
                                  evidence=[item.fact]) for item in findings]
    best_reason = compose_from_story(story.best_move_story)["because"] if story.best_move_story else ""
    return MoveAnalysisSchema(
        move_san=san, move_uci=pack.move_uci, classification=story.classification,
        eval_before=sf_before.eval, eval_after=sf_after.eval,
        eval_delta=(sf_after.eval - sf_before.eval) * (1 if before.turn else -1),
        best_move=sf_before.best_move, best_move_explanation=best_reason,
        continuation=verified.best_line,
        continuation_san=pv_to_san(pack.fen_before, verified.best_line, max_moves=12),
        position_delta=delta, concepts_matched=concepts,
        reasoning_chain=[item.fact for item in findings],
        explanation=explanation["because"], lesson=explanation["lesson"], explanation_source=source,
        headline=explanation["headline"], because=explanation["because"], line=explanation["line"],
        story_type=story.type, confidence=story.confidence, warnings=verified.warnings, debug=redact_debug(trace, api_key) if trace is not None else None,
        rate_limited=rate_limited, analysis_stage=stage, analysis_depth=pack.depth_reached,
        analysis_degraded=bool(verified.warnings), opening_name=opening_name, opening_book_hit=is_book,
        book_moves=book_moves, eval_source="client", ep_loss=story.ep_loss,
    )


@router.post("/explain", response_model=MoveAnalysisSchema)
def explain_move(request: ExplainMoveRequest, raw_req: Request) -> MoveAnalysisSchema:
    """Explain a legacy request using the same verified pipeline as structured evidence."""
    try:
        pack = from_legacy_request(request)
        return _explain_verified(pack, stage=request.analysis_stage, rate_limited=_explanation_rate_limited(raw_req),
                                 api_key=request.api_key, user_provider=request.user_provider,
                                 classification_override=request.classification_override, debug=request.debug)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _verified_position_result(board: chess.Board, lines: List[Line], depth: int) -> StockfishResult:
    if not lines:
        return client_eval_to_stockfish_result(None, board)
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
    return client_eval_to_stockfish_result(position, board)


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

        move_analysis = classify_client_move(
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
    try:
        if board_a.epd() != parse_fen(m.fen_after).epd():
            raise ValueError("position mismatch")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="FEN after mismatch") from exc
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
        res = _explain_verified(pack, stage=m.stage, rate_limited=_explanation_rate_limited(raw_req),
                                api_key=request.api_key, user_provider=request.user_provider,
                                classification_override=request.classification_override, index=m.index, debug=request.debug)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MoveExplanationItemSchema(
        index=m.index, san=res.move_san, uci=res.move_uci,
        fen_before=m.fen_before, fen_after=m.fen_after, classification=res.classification,
        classification_reason=res.best_move_explanation,
        eval_before=res.eval_before, eval_after=res.eval_after, eval_delta=res.eval_delta, ep_loss=res.ep_loss,
        best_move=res.best_move, best_move_uci=res.continuation[0] if res.continuation else "",
        continuation_san=res.continuation_san, position_delta=res.position_delta,
        concepts_matched=res.concepts_matched, reasoning_chain=res.reasoning_chain,
        explanation=res.explanation, lesson=res.lesson, explanation_source=res.explanation_source,
        rate_limited=res.rate_limited, headline=res.headline, because=res.because, line=res.line,
        story_type=res.story_type, confidence=res.confidence, warnings=res.warnings, debug=res.debug,
    )
