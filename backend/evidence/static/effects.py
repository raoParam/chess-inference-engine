"""Verified immediate effects of a single legal move."""

import chess

from backend.evidence.motifs.base import as_turn, capture_gain
from backend.evidence.types import Ledger, MoveEffect

EFFECT_IDS = {
    "develops_piece", "castles", "attacks_piece_or_pawn", "opens_line_for_bishop_or_rook",
    "takes_center_square", "defends_loose_piece", "creates_passed_pawn",
    "creates_doubled_or_isolated_pawn", "loses_castling_rights", "blocks_own_piece",
}


def describe_move_effects(ledger_before: Ledger, ledger_after: Ledger,
                          move: chess.Move | str) -> list[MoveEffect]:
    """Describe changes supported by matching snapshots, with signed weights."""
    before = chess.Board(ledger_before.fen)
    after = chess.Board(ledger_after.fen)
    move = before.parse_san(move) if isinstance(move, str) else move
    if move not in before.legal_moves:
        raise ValueError("Illegal move for effect snapshots")
    expected = before.copy(stack=False)
    expected.push(move)
    if expected.fen() != after.fen():
        raise ValueError("Effect snapshots do not match the move")
    side = before.turn
    own_before = ledger_before.white if side else ledger_before.black
    own_after = ledger_after.white if side else ledger_after.black
    enemy_after = ledger_after.black if side else ledger_after.white
    origin, target = map(chess.square_name, (move.from_square, move.to_square))
    kind = chess.piece_name(before.piece_type_at(move.from_square))
    san = before.san(move)
    effects: list[MoveEffect] = []

    def add(identifier, fact, squares, pieces, weight):
        effects.append(MoveEffect(identifier, f"{san} {fact}.",
                                  list(dict.fromkeys([origin, target, *squares])),
                                  list(dict.fromkeys([kind, *pieces])), weight))

    castles = before.is_castling(move)
    if castles:
        rook_from = chess.square_name(chess.square(7 if before.is_kingside_castling(move) else 0, chess.square_rank(move.from_square)))
        rook_to = chess.square_name(chess.square(5 if before.is_kingside_castling(move) else 3, chess.square_rank(move.from_square)))
        add("castles", f"moves the king from {origin} to {target} and the rook from {rook_from} to {rook_to}",
            [rook_from, rook_to], ["king", "rook"], 1.0)
    elif kind in ("knight", "bishop"):
        if own_after.development_count > own_before.development_count:
            add("develops_piece", f"develops the {kind} from {origin} to {target}", [], [], .95)
    if move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
        add("takes_center_square", f"occupies the central square {target}", [], [], .72)

    # A newly available capture must win material with this actual attacker.
    position = as_turn(after, side)
    for square, facts in enemy_after.pieces.items():
        if facts.piece == "king" or target not in facts.attackers:
            continue
        enemy_before = (ledger_before.black if side else ledger_before.white).pieces.get(square)
        if enemy_before and origin in enemy_before.attackers:
            continue
        capture = chess.Move(move.to_square, chess.parse_square(square))
        if facts.see_loss <= 0 or (capture_gain(position, capture) or 0) <= 0:
            continue
        defence = "defended" if facts.defenders else "undefended"
        add("attacks_piece_or_pawn", f"attacks the {defence} {square} {facts.piece}",
            [square, *facts.defenders], [facts.piece, *[enemy_after.pieces[s].piece for s in facts.defenders]], .88)

    for square, facts in own_after.pieces.items():
        if square == target or square not in own_before.pieces:
            continue
        old = own_before.pieces[square]
        if old.status == "loose" and not old.defenders and target in facts.defenders and facts.see_loss == 0:
            add("defends_loose_piece", f"protects the previously undefended {facts.piece} on {square}",
                [square], [facts.piece], .64)
        sq = chess.parse_square(square)
        if facts.piece in ("bishop", "rook") and old.piece == facts.piece:
            old_access = before.attacks(sq) - chess.SquareSet(before.occupied_co[side])
            new_access = after.attacks(sq) - chess.SquareSet(after.occupied_co[side])
            opened = new_access - old_access
            if move.from_square in before.attacks(sq) and len(opened) >= 2:
                add("opens_line_for_bishop_or_rook", f"opens a line for the {facts.piece} on {square}",
                    [square], [facts.piece], .65)
            if not castles and move.to_square in before.attacks(sq) and len(old_access - new_access) >= 2:
                add("blocks_own_piece", f"restricts the {facts.piece} on {square}",
                    [square], [facts.piece], -.55)
        if facts.piece == "pawn" and not castles:
            advance = sq + (8 if side else -8)
            if advance == move.to_square and not before.piece_at(advance):
                add("blocks_own_piece", f"blocks the advance of the {square} pawn",
                    [square], ["pawn"], -.8)

    def newly_created(attribute):
        previous = getattr(own_before.pawn_structure, attribute)
        current = getattr(own_after.pawn_structure, attribute)
        tracked = {target if kind == "pawn" and sq == origin else sq for sq in previous}
        return sorted(set(current) - tracked)

    for square in newly_created("passed"):
        add("creates_passed_pawn", f"creates a passed pawn on {square}", [square], ["pawn"], .9)
    for attribute in ("doubled", "isolated"):
        squares = newly_created(attribute)
        if squares:
            add("creates_doubled_or_isolated_pawn",
                f"creates {attribute} pawns on {' and '.join(squares)}" if len(squares) > 1
                else f"creates an {attribute} pawn on {squares[0]}" if attribute == "isolated"
                else f"creates doubled pawns on the {squares[0][0]}-file",
                squares, ["pawn"], -.85)
    if not castles and any(available and not own_after.king_zone.castling_rights[wing]
                           for wing, available in own_before.king_zone.castling_rights.items()):
        add("loses_castling_rights", "gives up castling rights", [], ["king"], -1.0)
    return sorted(effects, key=lambda effect: -abs(effect.weight))
