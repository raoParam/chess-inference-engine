"""Board-derived ledger facts and fact differences."""

import chess

from backend.evidence.ledger import build_ledger, ledger_delta


def setup(pieces: dict[str, str], turn: chess.Color = chess.WHITE) -> chess.Board:
    board = chess.Board(None)
    for square, symbol in pieces.items():
        board.set_piece_at(chess.parse_square(square), chess.Piece.from_symbol(symbol))
    board.turn = turn
    assert board.is_valid(), board.status()
    return board


def test_piece_attackers_defenders_exchange_and_status():
    board = setup({
        "g1": "K", "g8": "k", "d4": "Q", "d8": "r",
        "a3": "N", "h2": "P", "c2": "R", "b1": "B", "f5": "b",
    })
    original = board.fen()
    white = build_ledger(board).white
    queen = white.pieces["d4"]
    assert queen.attackers == ["d8"] and queen.defenders == []
    assert queen.see_loss == 9 and queen.see_gain == 5
    assert queen.status == "hanging"
    assert white.pieces["a3"].status == "loose"
    assert "a3" in white.loose_pieces
    assert white.pieces["h2"].status == "safe"
    rook = white.pieces["c2"]
    assert rook.attackers == ["f5"] and rook.defenders == ["b1", "a3"]
    assert rook.status == "attacked_defended" and rook.see_loss == 2
    assert board.fen() == original


def test_absolute_and_relative_pins_skewers_and_xrays():
    board = setup({
        "g1": "K", "e8": "k", "e1": "R", "e7": "n",
        "b1": "B", "c2": "p", "d3": "q",
        "a1": "R", "a4": "q", "a6": "p",
        "h1": "R", "h2": "P", "h7": "r",
    })
    ledger = build_ledger(board).white
    assert any((pin.pinner, pin.pinned, pin.behind, pin.absolute) == ("e1", "e7", "e8", True) for pin in ledger.pins)
    assert any((pin.pinner, pin.pinned, pin.behind, pin.absolute) == ("b1", "c2", "d3", False) for pin in ledger.pins)
    assert any((ray.slider, ray.front, ray.behind) == ("a1", "a4", "a6") for ray in ledger.skewers)
    assert any((ray.slider, ray.front, ray.behind) == ("h1", "h2", "h7") for ray in ledger.x_rays)


def test_king_zone_shield_files_castling_and_attackers():
    initial = build_ledger(chess.Board())
    assert initial.white.king_zone.castling_rights == {"kingside": True, "queenside": True}
    assert initial.black.king_zone.castling_rights == {"kingside": True, "queenside": True}
    assert initial.white.king_zone.king_in_centre
    board = setup({"g1": "K", "a8": "k", "f2": "P", "h2": "P", "h7": "r", "e4": "b"})
    zone = build_ledger(board).white.king_zone
    assert zone.king == "g1"
    assert zone.pawn_shield_count == 2
    assert zone.open_files == ["g"]
    assert zone.castling_rights == {"kingside": False, "queenside": False}
    assert not zone.king_in_centre
    assert zone.attackers_on_zone["g2"] == ["e4"]
    assert zone.attackers_on_zone["h2"] == ["h7"]


def test_pawn_structure_and_file_facts():
    board = setup({
        "g1": "K", "g8": "k",
        "a2": "P", "a4": "P", "c3": "P", "d4": "P", "f4": "P", "g5": "P",
        "a6": "p", "b5": "p", "c5": "p", "f3": "p",
    })
    ledger = build_ledger(board)
    pawns = ledger.white.pawn_structure
    assert pawns.isolated == ["a2", "a4"]
    assert pawns.doubled == ["a2", "a4"]
    assert "c3" in pawns.backward  # c4 is controlled by the b5 pawn.
    assert "g5" in pawns.passed and "g5" in pawns.protected_passed
    assert {"c3", "f4"} <= set(pawns.chain_bases)
    assert pawns.islands == 3
    assert pawns.island_files == [["a"], ["c", "d"], ["f", "g"]]
    assert ledger.white.files.open == ["e", "h"]
    assert ledger.white.files.half_open == ["b"]
    assert ledger.black.files.half_open == ["d", "g"]


def test_backward_pawn_requires_enemy_pawn_control_and_no_support():
    board = setup({"g1": "K", "g8": "k", "c3": "P", "d4": "P", "b5": "p"})
    assert build_ledger(board).white.pawn_structure.backward == ["c3"]
    board.set_piece_at(chess.B2, chess.Piece(chess.PAWN, chess.WHITE))
    assert "c3" not in build_ledger(board).white.pawn_structure.backward


def test_outposts_holes_bishop_pair_and_quality():
    board = setup({
        "g1": "K", "g8": "k", "c1": "B", "f1": "B", "e5": "N",
        "d4": "P", "f4": "P", "a2": "P", "b6": "p",
    })
    white = build_ledger(board).white
    assert "e5" in white.outposts
    assert "a3" in white.holes
    assert "e3" in white.holes
    assert white.bishop_pair
    assert white.bishop_quality == {"c1": "bad", "f1": "good"}
    assert white.development_count == 1
    board.set_piece_at(chess.D6, chess.Piece(chess.PAWN, chess.BLACK))
    assert "e5" not in build_ledger(board).white.outposts


def test_phase_and_ledger_delta():
    board = chess.Board()
    before = build_ledger(board)
    assert before.phase == "opening" and before.white.development_count == 0
    assert before.black.development_count == 0
    board.push_san("Nf3")
    after = build_ledger(board)
    difference = ledger_delta(before, after)
    assert difference.development["white"] == {
        "developed": [{"piece": "knight", "from": "g1", "to": "f3"}],
        "undeveloped_now": 3,
    }
    assert difference.development["black"] == {"developed": [], "undeveloped_now": 4}
    assert "white.development_count" not in difference.appeared
    assert "white.development_count" not in difference.disappeared
    assert difference.appeared["white.pieces.f3.piece"] == ["knight"]
    assert difference.disappeared["white.pieces.g1.piece"] == ["knight"]
    assert not ledger_delta(after, after).appeared
    assert not ledger_delta(after, after).disappeared
    board.fullmove_number = 20
    assert build_ledger(board).phase == "middlegame"
    endgame = setup({"e1": "K", "e8": "k", "a2": "P", "a8": "r"})
    assert build_ledger(endgame).phase == "endgame"
