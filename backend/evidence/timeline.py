"""Legal continuation replay, material accounting and static exchanges."""

from collections.abc import Sequence

import chess

from backend.evidence.types import Ply, Timeline

MATERIAL_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}


def material_balance(board: chess.Board, side: chess.Color) -> int:
    """Net material in pawns from the given side's perspective."""
    return sum(
        value * (len(board.pieces(piece, side)) - len(board.pieces(piece, not side)))
        for piece, value in MATERIAL_VALUES.items()
    )


def quiet_end(timeline: Timeline) -> int:
    """Return the number of plies through the last capture, or at most two quiet plies."""
    for index in range(len(timeline.plies) - 1, -1, -1):
        if timeline.plies[index].captured is not None:
            return index + 1
    return min(2, len(timeline.plies))


def replay(fen: str, ucis: Sequence[str], max_plies: int = 12) -> Timeline:
    """Replay legal moves; each ply records its mover's legal choices before moving.

    Material values retain the original mover's perspective throughout the line.
    The quiet-end index is a ply count (zero for an empty line).
    """
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("Invalid FEN position")
    if max_plies < 0:
        raise ValueError("max_plies must be nonnegative")
    mover = board.turn
    initial = material_balance(board, mover)
    plies: list[Ply] = []
    for uci in ucis[:max_plies]:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError(f"Illegal continuation move: {uci}")
        side = board.turn
        piece = board.piece_at(move.from_square)
        captured = board.piece_at(move.to_square)
        if board.is_en_passant(move):
            captured = chess.Piece(chess.PAWN, not side)
        san = board.san(move)
        legal_replies = board.legal_moves.count()
        board.push(move)
        plies.append(Ply(
            uci=move.uci(),
            san=san,
            side="white" if side else "black",
            piece=chess.piece_name(piece.piece_type),
            captured=chess.piece_name(captured.piece_type) if captured else None,
            is_check=board.is_check(),
            is_mate=board.is_checkmate(),
            legal_replies=legal_replies,
            forced=legal_replies == 1,
            material_after=material_balance(board, mover),
            fen_after=board.fen(),
        ))
    timeline = Timeline(plies=plies, quiet_end_index=0, material_swing=0)
    timeline.quiet_end_index = quiet_end(timeline)
    if timeline.quiet_end_index:
        timeline.material_swing = plies[timeline.quiet_end_index - 1].material_after - initial
    return timeline


def material_swing(fen: str, ucis: Sequence[str]) -> int:
    """Return the original mover's material change at the quiet end."""
    return replay(fen, ucis).material_swing


def _least_valuable_capture(board: chess.Board, square: chess.Square) -> chess.Move | None:
    attackers = sorted(
        board.attackers(board.turn, square),
        key=lambda origin: (MATERIAL_VALUES.get(board.piece_type_at(origin), 100), origin),
    )
    for origin in attackers:
        promotion = None
        if board.piece_type_at(origin) == chess.PAWN and chess.square_rank(square) in (0, 7):
            promotion = chess.QUEEN
        move = chess.Move(origin, square, promotion=promotion)
        if board.is_capture(move) and board.is_legal(move):
            return move
    return None


def see(board: chess.Board, square: chess.Square, side: chess.Color) -> int:
    """Static exchange value if side initiates a capture, in pawns.

    Alternate least-valued legal captures on the target square and recompute
    attackers after each removal to account for newly opened lines. Each
    subsequent side may decline a losing recapture. A negative value means the
    initiating capture loses material; no legal capture means zero.
    """
    position = board.copy(stack=False)
    if position.turn != side:
        position.turn = side
        position.ep_square = None
    target = position.piece_at(square)
    if target and (target.color == side or target.piece_type == chess.KING):
        return 0
    gains: list[int] = []
    while (move := _least_valuable_capture(position, square)) is not None:
        victim = position.piece_at(square)
        value = MATERIAL_VALUES.get(victim.piece_type, 0) if victim else MATERIAL_VALUES[chess.PAWN]
        if move.promotion:
            value += MATERIAL_VALUES[move.promotion] - MATERIAL_VALUES[chess.PAWN]
        gains.append(value)
        position.push(move)
    if not gains:
        return 0
    exchange = 0
    for value in reversed(gains[1:]):
        exchange = max(0, value - exchange)
    return gains[0] - exchange
