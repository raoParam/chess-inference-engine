"""Verified immediate effects of a single legal move."""

import chess

from backend.evidence.motifs.base import as_turn, capture_gain
from backend.evidence.timeline import MATERIAL_VALUES, replay
from backend.evidence.types import Ledger, MoveEffect

EFFECT_IDS = {
    "develops_piece", "castles", "attacks_piece_or_pawn", "opens_line_for_bishop_or_rook",
    "takes_center_square", "defends_loose_piece", "creates_passed_pawn",
    "creates_doubled_or_isolated_pawn", "loses_castling_rights", "blocks_own_piece",
    "pressure_on_weak_pawn", "activates_piece", "wins_material", "escapes_check", "opens_line_to_own_king",
}


def describe_move_effects(ledger_before: Ledger, ledger_after: Ledger,
                          move: chess.Move | str, trace=None, continuation=None) -> list[MoveEffect]:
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
        add("castles", "castles",
            [rook_from, rook_to], ["king", "rook"], 1.0)
    elif kind in ("knight", "bishop"):
        if own_after.development_count > own_before.development_count:
            add("develops_piece", f"develops the {kind}", [], [], .95)
    if move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
        add("takes_center_square", "occupies a central square", [], [], .72)
    if before.is_check():
        add("escapes_check", "gets out of check", [], ["king"], .92)
    victim = before.piece_at(move.to_square)
    if victim and before.is_capture(move):
        gain = capture_gain(before, move) or 0
        if gain > 0:
            captured = chess.piece_name(victim.piece_type)
            fact = f"wins the {captured}" if gain >= MATERIAL_VALUES[victim.piece_type] else f"wins material by taking the {captured}"
            if continuation is None or replay(before.fen(), [move.uci(), *continuation], max_plies=1 + len(continuation)).material_swing > 0:
                add("wins_material", fact, [], [captured], .96)

    # A newly available capture must win material with this actual attacker.
    position = as_turn(after, side)
    for square, facts in enemy_after.pieces.items():
        if facts.piece == "king" or target not in facts.attackers:
            continue
        enemy_before = (ledger_before.black if side else ledger_before.white).pieces.get(square)
        if enemy_before and origin in enemy_before.attackers:
            continue
        if facts.piece == "pawn" and len(facts.defenders) == 1 and enemy_after.pieces[facts.defenders[0]].piece == "king":
            add("pressure_on_weak_pawn", f"aims at the {square} pawn, which only the king defends",
                [square, *facts.defenders], ["pawn", "king"], .90)
        capture = chess.Move(move.to_square, chess.parse_square(square))
        if capture not in position.legal_moves:
            continue
        profitable = facts.see_loss > 0 and (capture_gain(position, capture) or 0) > 0
        if not profitable and facts.piece == "pawn":
            continue
        defence = "defended" if facts.defenders else "undefended"
        add("attacks_piece_or_pawn", f"attacks the {defence} {square} {facts.piece}",
            [square, *facts.defenders], [facts.piece, *[enemy_after.pieces[s].piece for s in facts.defenders]], .88 if profitable else .76)

    for square, facts in own_after.pieces.items():
        old_square = origin if square == target else square
        old_piece = own_before.pieces.get(old_square)
        if facts.piece in ("bishop", "rook", "queen") and old_piece and old_piece.piece == facts.piece:
            old_scope = before.attacks(chess.parse_square(old_square)) - chess.SquareSet(before.occupied_co[side])
            new_scope = after.attacks(chess.parse_square(square)) - chess.SquareSet(after.occupied_co[side])
            if len(new_scope) - len(old_scope) >= 3:
                location = "" if square == target else f" on {square}"
                add("activates_piece", f"gives the {facts.piece}{location} more room to move",
                    [old_square, square], [facts.piece], .68)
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
    if kind == "pawn" or before.is_capture(move):
        from backend.evidence.annotate import opened_king_lines
        for line_kind, slider, target_square in opened_king_lines(before, after, side):
            slider_name = chess.piece_name(after.piece_type_at(slider))
            add("opens_line_to_own_king", f"opens a {line_kind} toward the king for the enemy {slider_name}",
                [chess.square_name(slider), chess.square_name(target_square)], ["king", slider_name], -.95)
    if continuation and not any(effect.effect_id == "opens_line_to_own_king" for effect in effects):
        board = after.copy(stack=False)
        vacated = {move.from_square: before.piece_at(move.from_square)}
        if before.is_capture(move):
            captured_square = move.to_square if not before.is_en_passant(move) else move.to_square + (-8 if side else 8)
            vacated[captured_square] = before.piece_at(captured_square)
        for uci in continuation[:3]:
            reply = chess.Move.from_uci(uci)
            actor = board.turn
            pre_check = board.copy(stack=False)
            board.push(reply)
            if actor == side or not board.is_check():
                continue
            king = board.king(side)
            opened = False
            for checker in board.checkers():
                if board.piece_type_at(checker) not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
                    continue
                for square, piece in vacated.items():
                    if not piece or pre_check.piece_at(square) or square not in chess.SquareSet(chess.between(checker, king)):
                        continue
                    restored = pre_check.copy(stack=False)
                    restored.set_piece_at(square, piece)
                    if reply not in restored.legal_moves:
                        continue
                    restored.push(reply)
                    if restored.is_check():
                        continue
                    ray = f"{chess.square_name(square)[0]}-file" if chess.square_file(checker) == chess.square_file(king) else "diagonal toward the king"
                    add("opens_line_to_own_king", f"opens the {ray} for {pre_check.san(reply)}", [chess.square_name(checker), chess.square_name(king), chess.square_name(square)], ["king", chess.piece_name(board.piece_type_at(checker))], -.99)
                    opened = True
                    break
                if opened:
                    break
            if opened:
                break
    if trace is not None:
        from dataclasses import asdict
        conditions = {
            "castles": (1.0, "Move is not castling"),
            "develops_piece": (.95, "No increase in minor-piece development"),
            "takes_center_square": (.72, "Destination is outside d4, e4, d5 and e5"),
            "escapes_check": (.92, "Mover was not in check"),
            "wins_material": (.96, "No capture with positive exchange gain and net material gain at the quiet end"),
            "pressure_on_weak_pawn": (.90, "No newly attacked pawn defended only by its king"),
            "attacks_piece_or_pawn": (.88, "No newly attacked target with positive exchange gain"),
            "activates_piece": (.68, "No slider gains at least three accessible squares"),
            "defends_loose_piece": (.64, "No previously loose piece becomes safely defended"),
            "opens_line_for_bishop_or_rook": (.65, "No vacated blocker opens at least two accessible squares"),
            "blocks_own_piece": (-.8, "No pawn advance blocked or slider access reduced by at least two squares"),
            "creates_passed_pawn": (.9, "No newly passed pawn"),
            "creates_doubled_or_isolated_pawn": (-.85, "No newly doubled or isolated pawn"),
            "loses_castling_rights": (-1.0, "No castling right lost outside castling"),
            "opens_line_to_own_king": (-.95, "No pawn move or capture opens an enemy slider ray toward own king"),
        }
        trace.append({"move": san, "uci": move.uci(), "fired": [asdict(effect) for effect in effects],
                      "rejected": [{"id": identifier, "failed_condition": conditions[identifier][1],
                                    "weight": conditions[identifier][0]}
                                   for identifier in sorted(EFFECT_IDS - {effect.effect_id for effect in effects})]})
    return sorted(effects, key=lambda effect: -abs(effect.weight))
