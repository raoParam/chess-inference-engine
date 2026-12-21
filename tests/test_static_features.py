import chess
import pytest

from backend.evidence.static.features import FEATURES


def position(pieces):
    board = chess.Board(None)
    for token in ("Ka1 kh8 " + pieces).split():
        board.set_piece_at(chess.parse_square(token[1:]), chess.Piece.from_symbol(token[0]))
    return board


@pytest.mark.parametrize("feature,low,high", [
    ("development", "Nb1 Bc1", "Nc3 Bf4"),
    ("center_control", "Nh1", "Nd4 Pe4"),
    ("king_safety", "ra8", "Pa2 Pb2"),
    ("mobility", "Na2 Pa3 Pb2", "Qd4"),
    ("bishop_scope", "Bb2 Pa3 Pc3", "Bd4"),
    ("knight_outposts", "Nd4", "Nd5 Pc4"),
    ("rook_activity", "Ra2 Pa3", "Ra7"),
    ("pawn_structure_health", "Pa2 Pa3", "Pa2 Pb2"),
    ("space", "Nh1", "Nd5"),
    ("piece_coordination", "Qh4", "Qb2"),
    ("bishop_pair", "Bc1", "Bc1 Bf1"),
])
def test_feature_contrast(feature, low, high):
    function = FEATURES[feature]
    lower, higher = position(low), position(high)
    assert 0 <= function(lower, chess.WHITE) < function(higher, chess.WHITE) <= 1
    assert function(higher, chess.WHITE) == function(higher.mirror(), chess.BLACK)
