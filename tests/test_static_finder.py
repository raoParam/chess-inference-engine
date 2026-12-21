import chess

from backend.evidence.static.finder import find_static
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack


def compare(board, played, best):
    pack = EvidencePack(board.fen(), played, "fixture", 16,
                        [Line(20, None, 16, [best])], [Line(10, None, 16, [])])
    return {item.feature_id: item for item in find_static(verify_pack(pack)) if item.side == "mover"}


def test_nc3_blocks_c_pawn():
    board = chess.Board()
    findings = compare(board, "b1c3", "g1f3")
    assert findings["blocked_c_pawn"].value_played == 0
    assert findings["blocked_c_pawn"].value_best == 1
    assert findings["blocked_c_pawn"].hedge


def test_delay_castling():
    board = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6"):
        board.push_san(san)
    findings = compare(board, "d2d3", "e1g1")
    assert findings["king_in_centre"].value_best > findings["king_in_centre"].value_played


def test_creating_doubled_pawns():
    board = chess.Board("4k3/ppp5/8/8/8/2n5/PPP5/4K3 w - - 0 1")
    findings = compare(board, "b2c3", "e1e2")
    assert findings["doubled_pawns"].value_played < findings["doubled_pawns"].value_best
