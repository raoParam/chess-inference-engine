"""Conservative geometric mate patterns. Every example is a terminal FEN.

Named shapes require their checking and supporting pieces in the illustrated
relative positions. Reflections are allowed; pawn shapes retain pawn direction.
The broader edge patterns use actual flight-square coverage.
"""

import chess

from backend.evidence.motifs.base import LineContext, name
from backend.evidence.motifs.registry import motif
from backend.evidence.types import MotifEvidence


# Pattern, diagram, essential pieces (the defending king is implicit).
SHAPES = (
    ("scholars_mate", "r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4", "Qf7 Bc4"),
    ("fools_mate", "rnbqkbnr/ppppp2p/5p2/6pQ/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 1 3", "Qh5 pf6 pg5"),
    ("legal_mate", "3q1b2/4kB2/3p4/3NN3/8/8/8/K7 b - - 0 1", "Nd5 Ne5 Bf7"),
    ("anastasia_mate", "8/4N1pk/8/7R/8/8/8/K7 b - - 0 1", "Ne7 pg7 Rh5"),
    ("arabian_mate", "7k/7R/5N2/8/8/8/8/K7 b - - 0 1", "Rh7 Nf6"),
    ("boden_mate", "2kr4/3p4/B7/8/5B2/8/8/K7 b - - 0 1", "Ba6 Bf4 rd8 pd7"),
    ("damiano_mate", "5rk1/6pQ/6P1/8/8/8/8/K7 b - - 0 1", "Qh7 Pg6 rf8 pg7"),
    ("dovetail_mate", "8/8/8/8/6p1/5pk1/7Q/6K1 b - - 0 1", "Qh2 pf3 pg4"),
    ("epaulette_mate", "5rkr/8/6Q1/8/8/8/8/K7 b - - 0 1", "Qg6 rf8 rh8"),
    ("hook_mate", "4R3/4kp2/5N2/4P3/8/8/8/K7 b - - 0 1", "Re8 Nf6 Pe5 pf7"),
    ("opera_mate", "3Rk3/5p2/8/6B1/8/8/8/K7 b - - 0 1", "Rd8 Bg5 pf7"),
    ("swallows_tail_mate", "3r1r2/4k3/R3Q3/8/8/8/8/K7 b - - 0 1", "Qe6 rd8 rf8"),
    ("blackburne_mate", "5rk1/7B/8/6N1/8/8/1B6/K7 b - - 0 1", "Bh7 Bb2 Ng5 rf8"),
    ("vukovic_mate", "4k3/4R3/4NK2/8/8/8/8/8 b - - 0 1", "Re7 Ne6 Kf6"),
    ("lolli_mate", "6k1/5pQ1/5Pp1/8/8/8/8/K7 b - - 0 1", "Qg7 Pf6 pf7 pg6"),
    ("greco_mate", "7k/6p1/8/7Q/2B5/8/8/K7 b - - 0 1", "Qh5 Bc4 pg7"),
    ("pillsburys_mate", "5rk1/5p1p/5B2/8/8/8/8/K5R1 b - - 0 1", "Rg1 Bf6 rf8 pf7 ph7"),
    ("morphys_mate", "7k/7p/5B2/8/8/8/8/K5R1 b - - 0 1", "Bf6 Rg1 ph7"),
    ("max_lange_mate", "6Q1/5Bpk/7p/8/8/8/8/K7 b - - 0 1", "Qg8 Bf7 pg7 ph6"),
    ("kill_box_mate", "8/8/R7/k7/2Q5/8/8/K7 b - - 0 1", "Ra6 Qc4"),
    ("corner_mate", "7k/5N1p/8/8/8/8/8/K5R1 b - - 0 1", "Nf7 Rg1 ph7"),
)

EDGE_EXAMPLES = {
    "smothered_mate": "6rk/5Npp/8/8/8/8/8/K7 b - - 0 1",
    "back_rank_mate": "R5k1/5ppp/8/8/8/8/8/K7 b - - 0 1",
    "ladder_mate": "R5k1/1R6/8/8/8/8/8/K7 b - - 0 1",
    "corridor_mate": "8/8/2p1p3/2pkp3/2p1p3/8/8/K2R4 b - - 0 1",
    "generic_mate": "7k/6Q1/5K2/8/8/8/8/8 b - - 0 1",
}


def _shape(board: chess.Board, diagram: str, essential: str) -> bool:
    """Require the diagram's relative geometry and real checking piece."""
    reference = chess.Board(diagram)
    origin = reference.king(chess.BLACK)
    # Retain the edge distances as well as the relative piece positions.
    for transform in (lambda b: b, lambda b: b.transform(chess.flip_horizontal)):
        candidate = transform(board)
        target = candidate.king(chess.BLACK)
        if chess.square_rank(target) != chess.square_rank(origin):
            continue
        if min(chess.square_file(target), 7 - chess.square_file(target)) != min(chess.square_file(origin), 7 - chess.square_file(origin)):
            continue
        shift = chess.square_file(target) - chess.square_file(origin)
        matched = True
        for token in essential.split():
            square = chess.parse_square(token[1:])
            file = chess.square_file(square) + shift
            if not 0 <= file < 8:
                matched = False
                break
            actual = chess.square(file, chess.square_rank(square))
            if candidate.piece_at(actual) != chess.Piece.from_symbol(token[0]):
                matched = False
                break
            if square in reference.checkers() and actual not in candidate.checkers():
                matched = False
                break
        if matched:
            return True
    return False


def _flights(board: chess.Board) -> dict[int, list[int]]:
    """For each adjacent square, return the actual blockers or attackers."""
    king = board.king(board.turn)
    result = {}
    for square in chess.SquareSet(chess.BB_KING_ATTACKS[king]):
        if board.color_at(square) == board.turn:
            result[square] = [square]
            continue
        position = board.copy(stack=False)
        position.remove_piece_at(king)
        position.remove_piece_at(square)
        result[square] = list(position.attackers(not board.turn, square))
    return result


def classify_mate(board: chess.Board) -> str | None:
    """Choose the most specific supported pattern of a legal checkmate."""
    if not board.is_checkmate():
        return None
    normalized = board if board.turn == chess.BLACK else board.mirror()
    for pattern, diagram, essential in SHAPES:
        if _shape(normalized, diagram, essential):
            return pattern
    king = board.king(board.turn)
    flights = _flights(board)
    checkers = list(board.checkers())
    if len(checkers) == 1:
        checker = checkers[0]
        kind = board.piece_type_at(checker)
        blocked = {sq for sq in flights if board.color_at(sq) == board.turn}
        if kind == chess.KNIGHT and blocked == set(flights):
            return "smothered_mate"
        if kind in (chess.ROOK, chess.QUEEN):
            rank, file = chess.square_rank(king), chess.square_file(king)
            same_rank = chess.square_rank(checker) == rank
            same_file = chess.square_file(checker) == file
            inward = [sq for sq in flights if chess.square_rank(sq) != rank]
            if same_rank and rank == (0 if board.turn else 7) and set(inward) <= blocked:
                return "back_rank_mate"
            if (same_rank and rank in (0, 7)) or (same_file and file in (0, 7)):
                inner = [sq for sq in flights if (chess.square_rank(sq) != rank if same_rank else chess.square_file(sq) != file)]
                common = set.intersection(*(set(flights[sq]) for sq in inner))
                if any(board.color_at(sq) != board.turn and board.piece_type_at(sq) in (chess.ROOK, chess.QUEEN) for sq in common):
                    return "ladder_mate"
            lateral = [sq for sq in flights if (chess.square_rank(sq) != rank if same_rank else chess.square_file(sq) != file)]
            if lateral and set(lateral) <= blocked:
                return "corridor_mate"
    return "generic_mate"


@motif("mate_pattern")
def mate_pattern(ctx: LineContext, trace=None) -> MotifEvidence | None:
    board = ctx.boards[-1]
    pattern = classify_mate(board)
    if pattern is None:
        if trace is not None:
            ctx.reject(trace, 'mate_pattern', 'pattern is None')
        return None
    king = board.king(board.turn)
    checkers = list(board.checkers())
    squares = {king, *checkers}
    works = []
    for square, guards in _flights(board).items():
        squares.add(square)
        squares.update(guards)
        if board.color_at(square) == board.turn:
            works.append(f"{name(square)} is blocked by the king's own {chess.piece_name(board.piece_type_at(square))}.")
        else:
            pieces = " and ".join(f"the {chess.piece_name(board.piece_type_at(guard))} on {name(guard)}" for guard in guards)
            works.append(f"{name(square)} is covered by {pieces}.")
    plies = ctx.timeline.plies
    chain = []
    for index, ply in enumerate(plies[:-1]):
        if ply.captured in ("queen", "rook", "bishop", "knight") and ctx.boards[index].turn == board.turn:
            if all(reply.forced for reply in plies[index + 1:-1] if reply.side == ply.side):
                chain = [{"san": item.san, "forced": item.forced, "captured": item.captured} for item in plies[index:]]
                break
    label = pattern.replace("_", " ")
    return ctx.evidence(
        pattern, not board.turn, len(plies) - 1, sorted(squares),
        sorted({chess.piece_name(board.piece_type_at(square)) for square in squares if board.piece_at(square)}),
        {"king": name(king), "checkers": [name(sq) for sq in checkers], "sacrifice_chain": chain},
        works, [], f"{plies[-1].san} delivers {label}: the king on {name(king)} has no escape.",
    )
