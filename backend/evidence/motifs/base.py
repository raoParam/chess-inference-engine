"""Shared context and legal countermeasure checks for motif detectors."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, Literal

import chess

from backend.evidence.timeline import MATERIAL_VALUES, material_balance, replay, see
from backend.evidence.ledger import _rays
from backend.evidence.types import Countermeasure, Impact, Ledger, Line, MotifEvidence, Pin, Ray, Timeline, VerifiedPack
from backend.inference.classifier import expected_points

LineName = Literal["played", "best", "threat"]
DefenceCheck = Callable[[chess.Board, chess.Move], bool | None]


def name(square: chess.Square) -> str:
    return chess.square_name(square)


def value(piece: chess.Piece) -> int:
    return MATERIAL_VALUES.get(piece.piece_type, 100)


def material_phrase(points: int, pieces: Sequence[str] = ()) -> str:
    """Describe an exact material gain by its pieces when their values match."""
    units = f"{points} {'point' if abs(points) == 1 else 'points'}"
    piece_values = {chess.piece_name(kind): amount for kind, amount in MATERIAL_VALUES.items()}
    if points > 0 and pieces and all(piece in piece_values for piece in pieces):
        if sum(piece_values[piece] for piece in pieces) == points:
            if len(pieces) == 1:
                return f"the {pieces[0]} ({units})"
            return f"{' and '.join('a ' + piece for piece in pieces)} ({units})"
    return units


def as_turn(board: chess.Board, side: chess.Color) -> chess.Board:
    position = board.copy(stack=False)
    if position.turn != side:
        position.turn = side
        position.ep_square = None
    return position


def capture_gain(board: chess.Board, move: chess.Move) -> int | None:
    """Evaluate this particular legal initiating capture using the SEE swap."""
    if move not in board.legal_moves or not board.is_capture(move):
        return None
    victim = board.piece_at(move.to_square)
    if victim and victim.piece_type == chess.KING:
        return None
    gain = value(victim) if victim else 1
    if move.promotion:
        gain += MATERIAL_VALUES[move.promotion] - 1
    position = board.copy(stack=False)
    position.push(move)
    return gain - max(0, see(position, move.to_square, position.turn))


def responses(
    board: chess.Board, label: str, predicate: Callable[[chess.Move], bool],
    check: DefenceCheck,
) -> Countermeasure:
    """Check each matching legal reply, distinguishing availability from effectiveness."""
    outcomes: list[tuple[str, bool | None]] = []
    for move in board.legal_moves:
        if not predicate(move):
            continue
        position = board.copy(stack=False)
        position.push(move)
        outcomes.append((board.san(move), check(position, move)))
    if not outcomes:
        return Countermeasure(label, False, "No legal move matches this option.", False)
    effective = any(result is True for _, result in outcomes)
    unknown = any(result is None for _, result in outcomes)
    status = {True: "effective", False: "ineffective", None: "unknown"}
    detail = "Legal options: " + ", ".join(f"{san} ({status[result]})" for san, result in outcomes[:3])
    if len(outcomes) > 3:
        detail += f" (+{len(outcomes) - 3} more)"
    detail += (
        f". Static checks: {sum(result is True for _, result in outcomes)} effective, "
        f"{sum(result is False for _, result in outcomes)} ineffective, "
        f"{sum(result is None for _, result in outcomes)} unknown."
    )
    return Countermeasure(label, True, detail, True if effective else None if unknown else False)


def material_defence(
    board: chess.Board, targets: Sequence[chess.Square],
    *, baseline: chess.Board | None = None,
) -> DefenceCheck:
    """Check the resulting material balance and immediate SEE on tracked targets.

    The baseline is the position before the material loss being assessed. A target
    moved by the defender is tracked to its new square. An unresolved counter-check
    can make a future exchange unknown.
    """
    attacker = not board.turn
    initial = material_balance(baseline if baseline is not None else board, attacker)
    cache: dict[chess.Move, bool | None] = {}

    def check(position: chess.Board, reply: chess.Move) -> bool | None:
        if reply in cache:
            return cache[reply]
        if position.is_checkmate() or position.is_stalemate():
            result = True
        else:
            tracked = {
                reply.to_square if square == reply.from_square else square
                for square in targets
            }
            # Include a recapturing defender on a relevant contested square.
            mask = sum(chess.BB_SQUARES[square] for square in tracked)
            gain = max(
                (capture_gain(position, move) or 0
                 for move in position.generate_legal_captures(to_mask=mask)),
                default=0,
            )
            net = material_balance(position, attacker) - initial + max(0, gain)
            if net > 0:
                result = False
            elif position.is_check() and any(
                position.piece_at(square) is not None and position.color_at(square) != attacker
                for square in tracked
            ):
                result = None
            else:
                result = True
        cache[reply] = result
        return result

    return check


def mate_defence(position: chess.Board, _reply: chess.Move) -> bool:
    """A legal reply avoids the immediate mate threat if no mate in one remains."""
    if position.is_checkmate() or position.is_stalemate():
        return True
    for move in list(position.legal_moves):
        if not position.gives_check(move):
            continue
        position.push(move)
        mate = position.is_checkmate()
        position.pop()
        if mate:
            return False
    return True


def checking_defence(position: chess.Board, reply: chess.Move) -> bool | None:
    """A remaining check can perpetuate a sequence, but does not prove repetition."""
    if not mate_defence(position, reply):
        return False
    return None if any(position.gives_check(move) for move in position.legal_moves) else True


def combine_defences(*checks: DefenceCheck) -> DefenceCheck:
    def check(position: chess.Board, reply: chess.Move) -> bool | None:
        outcomes = [evaluate(position, reply) for evaluate in checks]
        if any(outcome is False for outcome in outcomes):
            return False
        return None if any(outcome is None for outcome in outcomes) else True
    return check


def promotion_defence(pawn: chess.Square) -> DefenceCheck:
    """Check legal immediate promotions including the ensuing static exchange."""
    def check(position: chess.Board, _reply: chess.Move) -> bool | None:
        if position.piece_at(pawn) != chess.Piece(chess.PAWN, position.turn):
            return True
        for move in position.generate_legal_moves(from_mask=chess.BB_SQUARES[pawn]):
            if not move.promotion:
                continue
            after = position.copy(stack=False)
            after.push(move)
            gain = material_balance(after, position.turn) - material_balance(position, position.turn)
            if gain > max(0, see(after, move.to_square, after.turn)) or after.is_checkmate():
                return False
        return None if position.is_check() else True
    return check


def captures_square(board: chess.Board, square: chess.Square) -> list[chess.Move]:
    return [move for move in board.generate_legal_captures() if move.to_square == square]


def _ep(line: Line | None, mover: chess.Color, rating=None) -> float | None:
    if line is None:
        return None
    if line.mate:
        return float((line.mate > 0) == mover)
    if line.cp is not None:
        return expected_points(line.cp / 100, mover, rating)
    return None


@dataclass
class LineContext:
    verified: VerifiedPack
    name: LineName
    timeline: Timeline
    boards: list[chess.Board]
    ledgers: list[Ledger]
    played: Timeline
    best: Timeline
    prior_move: tuple[chess.Board, chess.Move] | None = None
    _ray_cache: dict[tuple[int, chess.Color], tuple[list[Pin], list[Ray], list[Ray]]] = field(default_factory=dict)

    @cached_property
    def reply_notes(self):
        from backend.evidence.annotate import annotate_line
        return annotate_line(self.boards[1].fen(), self.verified.reply_line, max_plies=6) if self.name == "played" else []

    @property
    def mover(self) -> chess.Color:
        return chess.Board(self.verified.pack.fen_before).turn

    def swing_for(self, side: chess.Color) -> int:
        return self.timeline.material_swing * (1 if self.boards[0].turn == side else -1)

    def rays(self, index: int, side: chess.Color) -> tuple[list[Pin], list[Ray], list[Ray]]:
        """Read ray facts from the verified board, checking supplied ledger snapshots."""
        key = (index, side)
        if key not in self._ray_cache:
            actual = _rays(self.boards[index], side)
            if index < len(self.ledgers):
                supplied = self.ledgers[index].white if side else self.ledgers[index].black
                supplied_rays = (supplied.pins, supplied.skewers, supplied.x_rays)
                if supplied_rays == actual:
                    actual = supplied_rays
            self._ray_cache[key] = actual
        return self._ray_cache[key]

    def reject(self, trace, motif_id, condition, *, ply_index=None):
        trace.append({"id": motif_id, "line": self.name, "ply_index": ply_index, "failed_condition": condition})

    def evidence(
        self, motif_id: str, actor: chess.Color, index: int, squares: list[chess.Square],
        pieces: list[str], roles: dict[str, Any], works: list[str],
        countermeasures: list[Countermeasure], fact: str,
    ) -> MotifEvidence:
        pack = self.verified.pack
        best_ep = _ep(pack.before_lines[0] if pack.before_lines else None, self.mover, pack.player_rating)
        played_ep = _ep(self.verified.played_eval, self.mover, pack.player_rating)
        line_ep = played_ep if self.name == "played" else best_ep
        baseline = best_ep if self.name == "played" else played_ep
        if self.name == "threat":
            line_ep = _ep(pack.threat.line if pack.threat else None, self.mover)
            baseline = best_ep
        mate_in = None
        if self.boards[-1].is_checkmate():
            winner = not self.boards[-1].turn
            mate_in = sum(board.turn == winner for board in self.boards[:-1])
            mate_in *= 1 if winner == self.mover else -1
            line_ep = float(winner == self.mover)
        if self.name == "best" and self.played.plies and self.played.plies[-1].is_mate:
            baseline = float(self.played.plies[-1].side == ("white" if self.mover else "black"))
        return MotifEvidence(
            motif_id=motif_id, side="mover" if actor == self.mover else "opponent",
            line=self.name, ply_index=index, squares=[name(sq) for sq in squares],
            pieces=pieces, roles=roles, works_because=works,
            countermeasures=countermeasures,
            impact=Impact(
                material_swing=self.swing_for(self.mover),
                mate_in=mate_in,
                ep_swing=round(line_ep - baseline, 4) if line_ep is not None and baseline is not None else None,
            ),
            certainty=min(0.9 if self.verified.warnings else 1.0, max(0.0, self.verified.confidence)),
            fact=fact,
        )


def prior_move_from_history(history_uci: list[str] | tuple[str, ...] | None, fen_before: str) -> tuple[chess.Board, chess.Move] | None:
    """Replay verified game history from startpos; fail closed on any mismatch or error."""
    if not history_uci:
        return None
    try:
        target_epd = chess.Board(fen_before).epd()
        board = chess.Board()
        prev_board: chess.Board | None = None
        last_move: chess.Move | None = None
        for uci in history_uci:
            mv = chess.Move.from_uci(uci)
            if mv not in board.legal_moves:
                return None
            prev_board = board.copy(stack=False)
            last_move = mv
            board.push(mv)
        if prev_board is None or last_move is None or board.epd() != target_epd:
            return None
        return prev_board, last_move
    except (ValueError, TypeError):
        return None


def contexts(
    verified: VerifiedPack, timelines: dict[LineName, Timeline] | None = None,
    ledgers: dict[LineName, list[Ledger]] | None = None,
) -> list[LineContext]:
    """Replay verified lines; only reuse a supplied timeline if it exactly matches."""
    pack = verified.pack
    prior = prior_move_from_history(pack.history_uci, pack.fen_before)
    definitions: list[tuple[LineName, str, list[str]]] = [
        ("played", pack.fen_before, verified.played_line),
        ("best", pack.fen_before, verified.best_line),
    ]
    if pack.threat:
        root = chess.Board(pack.fen_before)
        if not root.is_check():
            root.turn = not root.turn
            root.ep_square = None
            if root.epd() == chess.Board(pack.threat.fen).epd():
                definitions.append(("threat", pack.threat.fen, pack.threat.line.pv))
    derived = {key: replay(fen, moves, max_plies=len(moves)) for key, fen, moves in definitions}
    result = []
    for key, fen, moves in definitions:
        if not moves:
            continue
        board = chess.Board(fen)
        boards = [board.copy()]
        for uci in moves:
            board.push_uci(uci)
            boards.append(board.copy())
        timeline = derived[key]
        if timelines and timelines.get(key) == timeline:
            timeline = timelines[key]
        result.append(LineContext(
            verified, key, timeline, boards, (ledgers or {}).get(key, []),
            derived["played"], derived["best"],
            prior_move=prior if key in ("played", "best") else None,
        ))
    return result
