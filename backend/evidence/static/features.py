"""Normalized positional measurements, independent of the supplied score."""

import chess

from backend.evidence.ledger import _pawn_structure, _outposts_and_holes, _relative_rank

CENTER = (chess.D4, chess.E4, chess.D5, chess.E5)


def development(board: chess.Board, side: chess.Color) -> float:
    """Fraction of four minor-piece starting squares vacated, capped by survivors."""
    home = (chess.B1, chess.C1, chess.F1, chess.G1)
    home = home if side else tuple(chess.square_mirror(sq) for sq in home)
    minors = board.pieces(chess.KNIGHT, side) | board.pieces(chess.BISHOP, side)
    return min(1.0, len(minors - chess.SquareSet(home)) / 4)


def center_control(board: chess.Board, side: chess.Color) -> float:
    """Average center occupancy and attack count, capped at two per square."""
    return sum(min(2, len(board.attackers(side, sq)) + int(board.color_at(sq) == side)) for sq in CENTER) / 8


def king_safety(board: chess.Board, side: chess.Color) -> float:
    """Half pawn shield, half freedom from attacks on the king's neighbourhood."""
    king = board.king(side)
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[king]) | chess.SquareSet([king])
    forward = chess.square_rank(king) + (1 if side else -1)
    shield = [sq for sq in zone if chess.square_rank(sq) == forward]
    cover = sum(board.piece_at(sq) == chess.Piece(chess.PAWN, side) for sq in shield) / max(1, len(shield))
    safe = sum(not board.attackers(not side, sq) for sq in zone) / len(zone)
    return (cover + safe) / 2


def mobility(board: chess.Board, side: chess.Color) -> float:
    """Number of legal moves divided by 40, capped at one."""
    position = board.copy(stack=False)
    if position.turn != side:
        position.turn = side
        position.ep_square = None
    return min(1.0, position.legal_moves.count() / 40)


def bishop_scope(board: chess.Board, side: chess.Color) -> float:
    """Average accessible bishop squares divided by the maximum of thirteen."""
    bishops = board.pieces(chess.BISHOP, side)
    own = chess.SquareSet(board.occupied_co[side])
    return sum(len(board.attacks(sq) - own) for sq in bishops) / (13 * len(bishops)) if bishops else 0.0


def knight_outposts(board: chess.Board, side: chess.Color) -> float:
    """Occupied advanced pawn-supported, pawn-safe squares per two knights."""
    outposts, _ = _outposts_and_holes(board, side)
    return min(1.0, sum(chess.parse_square(sq) in board.pieces(chess.KNIGHT, side) for sq in outposts) / 2)


def rook_activity(board: chess.Board, side: chess.Color) -> float:
    """Per rook: half for an open file, quarter for half-open, half for seventh rank."""
    rooks = board.pieces(chess.ROOK, side)
    own = board.pieces(chess.PAWN, side)
    enemy = board.pieces(chess.PAWN, not side)
    score = 0.0
    for square in rooks:
        file = chess.BB_FILES[chess.square_file(square)]
        if not own & file:
            score += 0.25 if enemy & file else 0.5
        score += 0.5 * (_relative_rank(square, side) == 6)
    return score / len(rooks) if rooks else 0.0


def pawn_structure_health(board: chess.Board, side: chess.Color) -> float:
    """One minus the fraction of pawns with an isolated, doubled or backward flag."""
    facts = _pawn_structure(board, side)
    weaknesses = set(facts.isolated + facts.doubled + facts.backward)
    return 1 - len(weaknesses) / max(1, len(board.pieces(chess.PAWN, side)))


def space(board: chess.Board, side: chess.Color) -> float:
    """Fraction of opposing-half squares occupied or attacked by friendly pieces."""
    return sum(board.color_at(sq) == side or bool(board.attackers(side, sq))
               for sq in chess.SQUARES if _relative_rank(sq, side) >= 4) / 32


def piece_coordination(board: chess.Board, side: chess.Color) -> float:
    """Fraction of non-king pieces defended by another friendly piece."""
    pieces = chess.SquareSet(board.occupied_co[side]) - board.pieces(chess.KING, side)
    return sum(bool(board.attackers(side, sq)) for sq in pieces) / len(pieces) if pieces else 1.0


def bishop_pair(board: chess.Board, side: chess.Color) -> float:
    """One when bishops cover both color complexes, otherwise zero."""
    bishops = board.pieces(chess.BISHOP, side)
    return float(bool(bishops & chess.BB_LIGHT_SQUARES and bishops & chess.BB_DARK_SQUARES))


FEATURES = {feature.__name__: feature for feature in (
    development, center_control, king_safety, mobility, bishop_scope, knight_outposts,
    rook_activity, pawn_structure_health, space, piece_coordination, bishop_pair,
)}
