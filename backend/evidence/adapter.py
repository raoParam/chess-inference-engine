"""Map both existing explanation request formats to the internal evidence pack."""

import chess

from backend.evidence.types import EvidencePack, Line, Threat
from backend.explanation.level_adapter import estimate_level_from_elo
from backend.models import ExplainMoveRequest, MoveEvidenceSchema


def _line(position):
    return Line(position.score_cp, position.mate_in, position.depth,
                list(position.pv or ([position.best_move_uci] if position.best_move_uci else []))[:12])


def from_move_evidence(evidence: MoveEvidenceSchema, player_level: str | None = None) -> EvidencePack:
    """Translate root candidates and the played continuation, retaining history."""
    board = chess.Board(evidence.fen_before)
    move = chess.Move.from_uci(evidence.uci)
    if move not in board.legal_moves:
        raise ValueError("Illegal played move")
    after = board.copy(stack=False)
    after.push(move)
    if chess.Board(evidence.fen_after).epd() != after.epd():
        raise ValueError("Position mismatch after played move")
    before_eval, after_eval = evidence.eval_before, evidence.eval_after
    before = [_line(before_eval)]
    for candidate in sorted(before_eval.alt_lines, key=lambda line: line.multipv):
        line = _line(candidate)
        if line.pv and not any(existing.pv and existing.pv[0] == line.pv[0] for existing in before):
            before.append(line)
    played = before_eval.played_line
    after_lines = [_line(after_eval)]
    if played:
        played_line = _line(played)
        if played_line.pv and played_line.pv[0] == evidence.uci:
            if played_line.pv[1:]:
                mate = played_line.mate
                if mate and (mate > 0) == board.turn:
                    mate -= 1 if mate > 0 else -1
                after_lines.insert(0, Line(played_line.cp, mate, played_line.depth, played_line.pv[1:]))
            elif played_line.cp is not None:
                after_lines.insert(0, Line(played_line.cp, played_line.mate, played_line.depth, after_lines[0].pv))
    threat = Threat(evidence.threat.fen, evidence.threat.line.to_line()) if evidence.threat else None
    level = estimate_level_from_elo(evidence.player_rating) if evidence.player_rating else player_level or "intermediate"
    return EvidencePack(
        board.fen(), move.uci(), "client", before_eval.depth,
        before[:3], after_lines[:2], threat, list(evidence.history_uci or []), level, evidence.player_rating,
    )


def from_legacy_request(request: ExplainMoveRequest) -> EvidencePack:
    board = chess.Board(request.fen_before)
    move = board.parse_san(request.move)
    if request.evidence_pack:
        pack = request.evidence_pack.to_pack()
        if chess.Board(pack.fen_before).fen() != board.fen() or pack.move_uci != move.uci():
            raise ValueError("Evidence pack position or move differs from request")
        pack.player_level = request.player_level or "intermediate"
        return pack
    position = board.copy(stack=False)
    pv = []
    for token in (request.pv or ([request.best_move] if request.best_move else []))[:12]:
        try:
            candidate = position.parse_san(token)
            pv.append(candidate.uci())
            position.push(candidate)
        except ValueError:
            pv.append(token)
            break
    return EvidencePack(board.fen(), move.uci(), "client", request.analysis_depth,
                        [Line(round((request.eval_before or 0) * 100), None, request.analysis_depth, pv)],
                        [Line(round((request.eval_after or 0) * 100), None, request.analysis_depth, [])],
                        player_level=request.player_level or "intermediate")
