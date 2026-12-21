"""Compare positional features at the quiet ends of legal continuations."""

import chess

from backend.evidence.ledger import build_ledger, _pawn_structure, _bishop_facts
from backend.evidence.timeline import replay
from backend.evidence.types import Ledger, StaticFinding, VerifiedPack
from backend.evidence.static.features import FEATURES

PHASE_WEIGHTS = {
    "opening": {"development": 1, "center_control": 1, "king_safety": 1, "mobility": .8, "pawn_structure_health": .8},
    "middlegame": {"king_safety": 1, "piece_coordination": 1, "space": 1, "rook_activity": 1, "pawn_structure_health": 1},
    "endgame": {"king_activity": 1, "passed_pawns": 1, "rook_activity": 1, "pawn_structure_health": 1, "king_safety": .3},
}


def _end(verified: VerifiedPack, moves: list[str]) -> tuple[chess.Board, int]:
    timeline = replay(verified.pack.fen_before, moves)
    index = timeline.quiet_end_index
    return chess.Board(timeline.plies[index - 1].fen_after if index else verified.pack.fen_before), index


def _named_facts(board: chess.Board, side: chess.Color) -> dict[str, float]:
    pawns = _pawn_structure(board, side)
    own = board.pieces(chess.PAWN, side)
    king = board.king(side)
    adjacent = chess.SquareSet(chess.BB_KING_ATTACKS[king])
    forward = chess.square_rank(king) + (1 if side else -1)
    c_pawn = chess.C2 if side else chess.C7
    c_knight = chess.C3 if side else chess.C6
    _, bishop_quality = _bishop_facts(board, side)
    all_pawns = board.pawns
    return {
        "isolated_pawn": 1 - len(pawns.isolated) / max(1, len(own)),
        "doubled_pawns": 1 - len(pawns.doubled) / max(1, len(own)),
        "passed_pawns": min(1, len(pawns.passed) / 3),
        "king_in_centre": float(chess.square_file(king) not in (3, 4)),
        "king_activity": 1 - (abs(chess.square_file(king) - 3.5) + abs(chess.square_rank(king) - 3.5)) / 7,
        "luft": float(any(chess.square_rank(sq) == forward and not board.piece_at(sq)
                          and not board.attackers(not side, sq) for sq in adjacent)),
        "blocked_c_pawn": float(not (c_pawn in own and board.piece_at(c_knight) == chess.Piece(chess.KNIGHT, side))),
        "bad_bishop": 1 - sum(quality == "bad" for quality in bishop_quality.values()) / max(1, len(bishop_quality)),
        "open_file": min(1, sum(not all_pawns & chess.BB_FILES[chess.square_file(sq)]
                                 for sq in board.pieces(chess.ROOK, side)) / 2),
    }


LABELS = {
    "development": "piece development", "center_control": "central control", "king_safety": "king shelter",
    "mobility": "freedom of movement", "bishop_scope": "bishop scope", "knight_outposts": "knight outposts",
    "rook_activity": "rook activity on open files or the seventh rank", "pawn_structure_health": "pawn structure",
    "space": "space", "piece_coordination": "piece coordination", "bishop_pair": "the bishop pair",
    "isolated_pawn": "freedom from isolated pawns", "doubled_pawns": "freedom from doubled pawns",
    "passed_pawns": "passed pawns", "king_in_centre": "king shelter away from the centre",
    "king_activity": "king activity", "luft": "a flight square for the king",
    "blocked_c_pawn": "freedom to advance the c-pawn",
    "bad_bishop": "bishops less restricted by friendly pawns",
    "open_file": "rook access to open files",
}


def find_static(verified_pack: VerifiedPack, ledgers: dict[str, list[Ledger]] | None = None) -> list[StaticFinding]:
    """Return weighted directional differences; every finding is tentative."""
    played, played_index = _end(verified_pack, verified_pack.played_line)
    best, best_index = _end(verified_pack, verified_pack.best_line)
    supplied = (ledgers or {}).get("played", [])
    phase = supplied[played_index].phase if len(supplied) > played_index else build_ledger(played).phase
    mover = chess.Board(verified_pack.pack.fen_before).turn
    findings = []
    for side in (mover, not mover):
        actual = {key: function(played, side) for key, function in FEATURES.items()} | _named_facts(played, side)
        alternative = {key: function(best, side) for key, function in FEATURES.items()} | _named_facts(best, side)
        for key, value in actual.items():
            difference = value - alternative[key]
            if abs(difference) < 1e-9:
                continue
            weight = PHASE_WEIGHTS[phase].get(key, .65)
            if key in ("king_in_centre", "blocked_c_pawn") and phase != "opening":
                weight = .1
            label = LABELS[key]
            color = "White" if side else "Black"
            fact = f"{color} may have better {label} in the {'played' if difference > 0 else 'alternative'} line."
            findings.append(StaticFinding(key, "mover" if side == mover else "opponent",
                                          value, alternative[key], round(abs(difference) * weight, 4), phase, fact))
    return sorted(findings, key=lambda finding: -finding.gap)
