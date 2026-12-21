"""Static board facts for each side, without engine search."""

from dataclasses import asdict
from typing import Any, Literal

import chess

from backend.evidence.timeline import MATERIAL_VALUES, see
from backend.evidence.types import (
    DevelopmentDelta, Files, KingZone, Ledger, LedgerDelta, PawnStructure, PieceFacts, Pin, Ray, SideLedger,
)

ORTHOGONAL = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))


def _names(squares) -> list[str]:
    return [chess.square_name(square) for square in sorted(squares)]


def _value(piece: chess.Piece) -> int:
    return MATERIAL_VALUES.get(piece.piece_type, 100)


def _capture_gains(board: chess.Board, color: chess.Color) -> dict[chess.Square, int]:
    """Best nonnegative static exchange available to each actual capturing piece."""
    position = board.copy(stack=False)
    if position.turn != color:
        position.turn = color
        position.ep_square = None
    gains: dict[chess.Square, int] = {}
    for move in list(position.generate_legal_captures()):
        victim = position.piece_at(move.to_square)
        if victim and victim.piece_type == chess.KING:
            continue
        captured_value = _value(victim) if victim else MATERIAL_VALUES[chess.PAWN]
        if move.promotion:
            captured_value += MATERIAL_VALUES[move.promotion] - MATERIAL_VALUES[chess.PAWN]
        position.push(move)
        gain = captured_value - max(0, see(position, move.to_square, position.turn))
        position.pop()
        gains[move.from_square] = max(gains.get(move.from_square, 0), gain)
    return gains


def _pieces(board: chess.Board, color: chess.Color) -> dict[str, PieceFacts]:
    gains = _capture_gains(board, color)
    facts: dict[str, PieceFacts] = {}
    for square in chess.scan_forward(board.occupied_co[color]):
        piece = board.piece_at(square)
        attackers = board.attackers(not color, square)
        defenders = board.attackers(color, square)
        loss = max(0, see(board, square, not color)) if attackers and piece.piece_type != chess.KING else 0
        status: Literal["hanging", "loose", "attacked_defended", "safe"] = "safe"
        # Kings have no exchange value; their threats are recorded in the king zone.
        if piece.piece_type != chess.KING:
            if attackers and defenders:
                status = "attacked_defended"
            elif loss and not defenders:
                status = "hanging"
            elif not defenders:
                status = "loose"
        facts[chess.square_name(square)] = PieceFacts(
            piece=chess.piece_name(piece.piece_type),
            attackers=_names(attackers),
            defenders=_names(defenders),
            see_gain=gains.get(square, 0),
            see_loss=loss,
            status=status,
        )
    return facts


def _rays(board: chess.Board, color: chess.Color) -> tuple[list[Pin], list[Ray], list[Ray]]:
    """Record two occupied squares on each slider ray and classify their geometry."""
    pins: list[Pin] = []
    skewers: list[Ray] = []
    xrays: list[Ray] = []
    for origin in chess.scan_forward(board.occupied_co[color]):
        piece = board.piece_at(origin)
        if piece.piece_type == chess.ROOK:
            directions = ORTHOGONAL
        elif piece.piece_type == chess.BISHOP:
            directions = DIAGONAL
        elif piece.piece_type == chess.QUEEN:
            directions = ORTHOGONAL + DIAGONAL
        else:
            continue
        for df, dr in directions:
            file, rank = chess.square_file(origin) + df, chess.square_rank(origin) + dr
            occupied: list[chess.Square] = []
            while 0 <= file < 8 and 0 <= rank < 8:
                square = chess.square(file, rank)
                if board.piece_at(square):
                    occupied.append(square)
                    if len(occupied) == 2:
                        break
                file += df
                rank += dr
            if len(occupied) != 2:
                continue
            front_square, behind_square = occupied
            front, behind = board.piece_at(front_square), board.piece_at(behind_square)
            ray = Ray(chess.square_name(origin), chess.square_name(front_square), chess.square_name(behind_square))
            xrays.append(ray)
            if front.color == color or behind.color == color:
                continue
            if behind.piece_type == chess.KING and board.is_pinned(not color, front_square):
                pins.append(Pin(ray.slider, ray.front, ray.behind, True))
            elif _value(behind) > _value(front):
                pins.append(Pin(ray.slider, ray.front, ray.behind, False))
            elif _value(front) > _value(behind):
                skewers.append(ray)
    return pins, skewers, xrays


def _files(board: chess.Board, color: chess.Color) -> Files:
    own = board.pieces(chess.PAWN, color)
    enemy = board.pieces(chess.PAWN, not color)
    open_files: list[str] = []
    half_open: list[str] = []
    for file, mask in enumerate(chess.BB_FILES):
        if not (own & mask):
            (half_open if enemy & mask else open_files).append(chess.FILE_NAMES[file])
    return Files(open_files, half_open)


def _king_zone(board: chess.Board, color: chess.Color, files: Files) -> KingZone:
    king = board.king(color)
    file, rank = chess.square_file(king), chess.square_rank(king)
    nearby_files = range(max(0, file - 1), min(8, file + 2))
    forward_rank = rank + (1 if color else -1)
    pawns = board.pieces(chess.PAWN, color)
    shield = sum(chess.square(f, forward_rank) in pawns for f in nearby_files) if 0 <= forward_rank < 8 else 0
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[king]) | chess.SquareSet([king])
    attackers = {
        chess.square_name(square): _names(board.attackers(not color, square))
        for square in zone
        if board.attackers(not color, square)
    }
    return KingZone(
        king=chess.square_name(king),
        pawn_shield_count=shield,
        open_files=[chess.FILE_NAMES[f] for f in nearby_files if chess.FILE_NAMES[f] in files.open],
        castling_rights={
            "kingside": board.has_kingside_castling_rights(color),
            "queenside": board.has_queenside_castling_rights(color),
        },
        king_in_centre=file in (3, 4),
        attackers_on_zone=attackers,
    )


def _relative_rank(square: chess.Square, color: chess.Color) -> int:
    rank = chess.square_rank(square)
    return rank if color else 7 - rank


def _adjacent_pawns(pawns: chess.SquareSet, square: chess.Square) -> list[chess.Square]:
    file = chess.square_file(square)
    return [pawn for pawn in pawns if abs(chess.square_file(pawn) - file) == 1]


def _pawn_can_reach_attack(pawns: chess.SquareSet, square: chess.Square, color: chess.Color) -> bool:
    """Whether a pawn on an adjacent file could challenge the square by advancing."""
    return any(
        _relative_rank(pawn, color) < _relative_rank(square, color)
        for pawn in _adjacent_pawns(pawns, square)
    )


def _pawn_structure(board: chess.Board, color: chess.Color) -> PawnStructure:
    own = board.pieces(chess.PAWN, color)
    enemy = board.pieces(chess.PAWN, not color)
    isolated, doubled, backward, passed, protected, bases = ([] for _ in range(6))
    for square in own:
        name = chess.square_name(square)
        file = chess.square_file(square)
        adjacent = _adjacent_pawns(own, square)
        pawn_rank = _relative_rank(square, color)
        if not adjacent:
            isolated.append(name)
        if len(own & chess.BB_FILES[file]) > 1:
            doubled.append(name)
        blocked = any(
            abs(chess.square_file(other) - file) <= 1 and _relative_rank(other, color) > pawn_rank
            for other in enemy
        )
        pawn_defenders = board.attackers(color, square) & own
        if not blocked:
            passed.append(name)
            if pawn_defenders:
                protected.append(name)
        elif adjacent and all(_relative_rank(other, color) > pawn_rank for other in adjacent):
            advance = square + (8 if color else -8)
            if not board.piece_at(advance) and board.attackers(not color, advance) & enemy:
                backward.append(name)
        if not pawn_defenders and board.attacks(square) & own:
            bases.append(name)

    island_files: list[list[str]] = []
    for file, mask in enumerate(chess.BB_FILES):
        if own & mask:
            if file == 0 or not own & chess.BB_FILES[file - 1]:
                island_files.append([])
            island_files[-1].append(chess.FILE_NAMES[file])
    return PawnStructure(isolated, doubled, backward, passed, protected, bases, len(island_files), island_files)


def _outposts_and_holes(board: chess.Board, color: chess.Color) -> tuple[list[str], list[str]]:
    own = board.pieces(chess.PAWN, color)
    enemy = board.pieces(chess.PAWN, not color)
    outposts, holes = [], []
    for square in chess.SQUARES:
        rank = _relative_rank(square, color)
        # An outpost is a pawn-supported advanced square not challengeable by enemy pawns.
        if 3 <= rank <= 5 and board.attackers(color, square) & own:
            if square not in own and square not in enemy and not _pawn_can_reach_attack(enemy, square, not color):
                outposts.append(chess.square_name(square))
        # A hole on the third or fourth rank cannot be protected by an advancing friendly pawn.
        if rank in (2, 3) and square not in own and not _pawn_can_reach_attack(own, square, color):
            holes.append(chess.square_name(square))
    return outposts, holes


def _bishop_facts(board: chess.Board, color: chess.Color) -> tuple[bool, dict[str, Literal["good", "bad", "neutral"]]]:
    bishops = board.pieces(chess.BISHOP, color)
    pawns = board.pieces(chess.PAWN, color)
    quality: dict[str, Literal["good", "bad", "neutral"]] = {}
    for square in bishops:
        same_color = chess.BB_LIGHT_SQUARES if chess.BB_SQUARES[square] & chess.BB_LIGHT_SQUARES else chess.BB_DARK_SQUARES
        same = len(pawns & same_color)
        opposite = len(pawns) - same
        # A structural flag based on the color complex of friendly pawns.
        quality[chess.square_name(square)] = "bad" if same > opposite else "good" if opposite > same else "neutral"
    pair = bool(bishops & chess.BB_LIGHT_SQUARES and bishops & chess.BB_DARK_SQUARES)
    return pair, quality


def _side_ledger(board: chess.Board, color: chess.Color) -> SideLedger:
    pieces = _pieces(board, color)
    pins, skewers, xrays = _rays(board, color)
    files = _files(board, color)
    outposts, holes = _outposts_and_holes(board, color)
    bishop_pair, bishop_quality = _bishop_facts(board, color)
    back_rank = chess.BB_RANK_1 if color else chess.BB_RANK_8
    minor_pieces = board.pieces(chess.KNIGHT, color) | board.pieces(chess.BISHOP, color)
    return SideLedger(
        pieces=pieces,
        loose_pieces=[square for square, fact in pieces.items() if fact.status == "loose"],
        pins=pins,
        skewers=skewers,
        x_rays=xrays,
        king_zone=_king_zone(board, color, files),
        pawn_structure=_pawn_structure(board, color),
        files=files,
        outposts=outposts,
        holes=holes,
        bishop_pair=bishop_pair,
        bishop_quality=bishop_quality,
        development_count=len(minor_pieces & ~back_rank),
    )


def _phase(board: chess.Board) -> Literal["opening", "middlegame", "endgame"]:
    """Opening: first 12 moves with >=48 nonpawn points; endgame: <=20 points."""
    material = sum(
        value * (len(board.pieces(piece, chess.WHITE)) + len(board.pieces(piece, chess.BLACK)))
        for piece, value in MATERIAL_VALUES.items() if piece != chess.PAWN
    )
    if material <= 20:
        return "endgame"
    if board.fullmove_number <= 12 and material >= 48:
        return "opening"
    return "middlegame"


def build_ledger(board: chess.Board) -> Ledger:
    """Build both sides' static facts on a valid position without mutating it."""
    if not board.is_valid():
        raise ValueError("Invalid board position")
    return Ledger(_side_ledger(board, chess.WHITE), _side_ledger(board, chess.BLACK), _phase(board), board.fen())


def _flatten(value: Any, prefix: str = "") -> dict[str, list[Any]]:
    if isinstance(value, dict):
        facts: dict[str, list[Any]] = {}
        for key, child in value.items():
            facts.update(_flatten(child, f"{prefix}.{key}" if prefix else str(key)))
        return facts
    return {prefix: value if isinstance(value, list) else [value]}


def _development_delta(before: SideLedger, after: SideLedger, back_rank: str) -> DevelopmentDelta:
    """Match an unambiguous minor-piece departure from its home rank to a new square."""
    minor = {"knight", "bishop"}
    removed = {sq: fact.piece for sq, fact in before.pieces.items()
               if fact.piece in minor and (sq not in after.pieces or after.pieces[sq].piece != fact.piece)}
    added = {sq: fact.piece for sq, fact in after.pieces.items()
             if fact.piece in minor and (sq not in before.pieces or before.pieces[sq].piece != fact.piece)}
    developed = []
    for origin, piece in removed.items():
        if origin[1] != back_rank:
            continue
        # Multiple same-type departures/arrivals cannot be uniquely identified from snapshots.
        destinations = [sq for sq, kind in added.items() if kind == piece]
        if list(removed.values()).count(piece) == 1 and len(destinations) == 1:
            target = destinations[0]
            start, end = map(chess.parse_square, (origin, target))
            df = abs(chess.square_file(start) - chess.square_file(end))
            dr = abs(chess.square_rank(start) - chess.square_rank(end))
            reachable = (df, dr) in ((1, 2), (2, 1)) if piece == "knight" else df == dr and df > 0
            if target[1] != back_rank and reachable:
                developed.append({"piece": piece, "from": origin, "to": target})
    return {
        "developed": developed,
        "undeveloped_now": sum(sq[1] == back_rank and fact.piece in minor for sq, fact in after.pieces.items()),
    }


def ledger_delta(before: Ledger, after: Ledger) -> LedgerDelta:
    """Report changed facts by dotted field path, including added and removed list entries."""
    old = _flatten(asdict(before))
    new = _flatten(asdict(after))
    old.pop("fen", None)
    new.pop("fen", None)
    for key in ("white.development_count", "black.development_count"):
        old.pop(key)
        new.pop(key)
    appeared, disappeared = {}, {}
    for key in sorted(old.keys() | new.keys()):
        previous, current = old.get(key, []), new.get(key, [])
        added = [fact for fact in current if fact not in previous]
        removed = [fact for fact in previous if fact not in current]
        if added:
            appeared[key] = added
        if removed:
            disappeared[key] = removed
    return LedgerDelta(appeared, disappeared, {
        "white": _development_delta(before.white, after.white, "1"),
        "black": _development_delta(before.black, after.black, "8"),
    })
