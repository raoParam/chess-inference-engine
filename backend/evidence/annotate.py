"""Board-verified annotations for a legal continuation."""
import chess

from backend.evidence.timeline import MATERIAL_VALUES, material_balance, see
from backend.evidence.motifs.base import as_turn, capture_gain
from backend.evidence.ledger import _rays
from backend.evidence.types import PlyNote


def king_lines(board: chess.Board, color: chess.Color) -> set[tuple[str, int, int]]:
    """Unobstructed enemy slider rays to the king or its adjacent shelter."""
    king = board.king(color)
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[king]) | chess.SquareSet([king])
    lines = set()
    for target in zone:
        for slider in board.attackers(not color, target):
            piece = board.piece_type_at(slider)
            same_file = chess.square_file(slider) == chess.square_file(target)
            diagonal = abs(chess.square_file(slider) - chess.square_file(target)) == abs(chess.square_rank(slider) - chess.square_rank(target))
            if same_file and piece in (chess.ROOK, chess.QUEEN):
                lines.add(("file", slider, target))
            elif diagonal and piece in (chess.BISHOP, chess.QUEEN):
                lines.add(("diagonal", slider, target))
    return lines


def opened_king_lines(before: chess.Board, after: chess.Board, color: chess.Color):
    if before.king(color) != after.king(color):
        return []
    return sorted((kind, slider, target) for kind, slider, target in king_lines(after, color) - king_lines(before, color)
                  if before.piece_at(slider) == after.piece_at(slider))


def annotate_line(fen: str, ucis: list[str], max_plies: int = 8) -> list[PlyNote]:
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("Invalid FEN position")
    if max_plies < 0:
        raise ValueError("max_plies must be nonnegative")
    notes: list[PlyNote] = []
    for index, uci in enumerate(ucis[:max_plies]):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError(f"Illegal continuation move: {uci}")
        san = board.san(move)
        actor = board.turn
        piece = board.piece_at(move.from_square)
        victim = board.piece_at(move.to_square)
        tags = {}
        if board.is_capture(move):
            tags["capture"] = chess.piece_name(victim.piece_type) if victim else "pawn"
        if board.legal_moves.count() == 1:
            tags["forced"] = True
        after = board.copy(stack=False)
        after.push(move)
        if after.is_check():
            tags["check"] = True
        if after.is_checkmate():
            tags["mate"] = True
        gain = material_balance(after, actor) - material_balance(board, actor)
        # The offered piece must be takeable at a net loss even after the initial capture.
        if see(after, move.to_square, not actor) > max(0, gain):
            if index + 1 < len(ucis):
                reply = chess.Move.from_uci(ucis[index + 1])
                if reply.to_square == move.to_square and (capture_gain(after, reply) or 0) > max(0, gain):
                    taken = after.copy(stack=False)
                    taken.push(reply)
                    recovered = False
                    if index + 2 < len(ucis):
                        response = chess.Move.from_uci(ucis[index + 2])
                        if response in taken.legal_moves and taken.is_capture(response):
                            taken.push(response)
                            recovered = material_balance(taken, actor) >= material_balance(board, actor)
                    if not recovered:
                        tags["sacrifice"] = chess.piece_name(piece.piece_type)
        targets, threats = [], []
        position = as_turn(after, actor)
        for square in after.attacks(move.to_square):
            target = after.piece_at(square)
            if not target or target.color == actor:
                continue
            label = {"piece": chess.piece_name(target.piece_type), "square": chess.square_name(square)}
            new_attack = square not in board.attacks(move.from_square) or board.piece_at(square) != target
            if new_attack and (target.piece_type == chess.KING or MATERIAL_VALUES.get(target.piece_type, 0) >= 3):
                targets.append(label)
            if target.piece_type != chess.KING and (capture_gain(position, chess.Move(move.to_square, square)) or 0) > 0:
                threats.append(label)
        if len(targets) >= 2:
            tags["double_attack"] = targets
        if threats:
            tags["threatens"] = threats
        if piece.piece_type == chess.KING and not board.is_castling(move):
            home_rank = 0 if actor else 7
            displaced = chess.square_rank(move.to_square) != home_rank and (board.is_check() or board.is_capture(move))
            if displaced:
                tags["king_displaced"] = True
                tags["king_displacement_reason"] = "left_shelter"
        if not board.is_castling(move) and board.has_castling_rights(actor) and not after.has_castling_rights(actor):
            tags["king_displaced"] = True
            tags.setdefault("king_displacement_reason", "lost_castling_rights")
        for color in (actor, not actor):
            for kind, slider, target in opened_king_lines(board, after, color):
                tags.setdefault(f"opens_{kind}_toward_king", []).append({
                    "king_side": "white" if color else "black", "slider": chess.square_name(slider),
                    "target": chess.square_name(target), "piece": chess.piece_name(after.piece_type_at(slider))})
        pins, _, _ = _rays(after, actor)
        prior, _, _ = _rays(board, actor)
        if new_pins := [pin for pin in pins if pin not in prior]:
            tags["pin_created"] = [{"pinner": pin.pinner, "pinned": pin.pinned, "behind": pin.behind} for pin in new_pins]
        notes.append(PlyNote(uci, san, "white" if actor else "black", tags))
        board = after
    return notes


def narrate_line(notes: list[PlyNote], *, concise: bool = False) -> str:
    """Describe concrete events without inferring an unverified forced sequence."""
    clauses = []
    displaced = False
    for note in notes:
        tags = note.tags
        details = []
        if tags.get("double_attack") and not (concise and tags.get("check")):
            pieces = [target["piece"] for target in tags["double_attack"]]
            details.append("attacks " + " and ".join("the " + piece for piece in pieces))
        elif tags.get("capture") and not concise:
            details.append("takes the " + tags["capture"])
        if tags.get("forced"):
            details.append("is forced")
        if tags.get("mate"):
            details.append("mates")
        elif tags.get("check"):
            details.append("checks")
        if tags.get("king_displaced") and not displaced:
            details.append("loses castling rights" if tags.get("king_displacement_reason") == "lost_castling_rights" else "king leaves shelter")
            displaced = True
        if tags.get("sacrifice"):
            details.append("offers the " + tags["sacrifice"])
        if not concise:
            if tags.get("threatens") and not tags.get("double_attack"):
                targets = [target["piece"] + " on " + target["square"] for target in tags["threatens"]]
                details.append("threatens the " + " and the ".join(targets))
            for kind in ("file", "diagonal"):
                for ray in tags.get(f"opens_{kind}_toward_king", []):
                    details.append(f"opens a {kind} toward the {ray['king_side']} king for the {ray['piece']} on {ray['slider']}")
            for pin in tags.get("pin_created", []):
                details.append(f"pins the piece on {pin['pinned']} with the piece on {pin['pinner']}")
        clauses.append(note.san + (" (" + ", ".join(details) + ")" if details else ""))
    return ", then ".join(clauses)
