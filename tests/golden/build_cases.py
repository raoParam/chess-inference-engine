"""Build the hand-authored golden positions and validate every continuation."""

import json
from pathlib import Path

import chess

CASES_PATH = Path(__file__).with_name("cases.jsonl")


def position(*sans: str) -> chess.Board:
    board = chess.Board()
    for san in sans:
        board.push_san(san)
    assert board.is_valid()
    return board


def line(cp: int | None, *pv: str, mate: int | None = None) -> dict:
    return {"cp": cp, "mate": mate, "depth": 16, "pv": list(pv)}


def replay(board: chess.Board, pv: list[str]) -> chess.Board:
    board = board.copy()
    for uci in pv:
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves, (board.fen(), uci)
        board.push(move)
    return board


def case(
    case_id: str, description: str, board: chess.Board, move: str,
    before: list[dict], after: list[dict], classification: str,
    story: str, motifs: list[str], squares: list[str],
    forbidden: list[str] | None = None,
    also_ok: list[str] | None = None,
    effect_ids: list[str] | None = None,
) -> dict:
    assert board.is_valid()
    after_board = replay(board, [move])
    for root, lines in ((board, before), (after_board, after)):
        for item in lines:
            replay(root, item["pv"])
    return {
        "id": case_id, "description": description, "fen_before": board.fen(),
        "move_uci": move, "before_lines": before, "after_lines": after,
        "threat": None, "classification_expected": classification,
        "expect": {
            "story_type": story, "motif_ids": motifs,
            "must_mention_squares": squares, "must_not_mention": forbidden or [],
        } | ({"also_ok": also_ok} if also_ok is not None else {})
          | ({"effect_ids": effect_ids} if effect_ids is not None else {}),
    }


def mating_replies(board: chess.Board) -> list[str]:
    replies = []
    for move in board.legal_moves:
        board.push(move)
        if board.is_checkmate():
            replies.append(move.uci())
        board.pop()
    return replies


def build_cases() -> list[dict]:
    cases = [
        case(
            "scholar_mate_allowed", "Black permits Scholar's mate on f7.",
            position("e4", "e5", "Qh5", "Nc6", "Bc4"), "g8f6",
            [line(35, "g7g6", "h5f3"), line(900, "g8f6")],
            [line(None, "h5f7", mate=1)], "BLUNDER", "TACTICAL",
            ["mate_against", "scholars_mate"], ["f7"],
        ),
        case(
            "legal_mate_allowed", "Black takes the queen and allows Légal's mate.",
            position("e4", "e5", "Nf3", "d6", "Bc4", "Bg4", "Nc3", "g6", "Nxe5"),
            "g4d1", [line(50, "d6e5", "d1g4"), line(900, "g4d1", "c4f7", "e8e7", "c3d5")],
            [line(None, "c4f7", "e8e7", "c3d5", mate=2)],
            "BLUNDER", "TACTICAL", ["mate_against", "legal_mate"], ["f7", "d5"],
        ),
        case(
            "queen_hangs", "White takes e5 with the queen and loses it to the knight.",
            position("e4", "e5", "Qh5", "Nc6"), "h5e5",
            [line(10, "h5f3"), line(-800, "h5e5", "c6e5")],
            [line(-800, "c6e5")], "BLUNDER", "TACTICAL",
            ["hanging_piece"], ["e5"], also_ok=["bad_exchange"],
        ),
        case(
            "back_rank_played", "The rook mates the trapped king on the back rank.",
            chess.Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"), "a1a8",
            [line(None, "a1a8", mate=1)], [line(None)], "BEST", "TACTICAL",
            ["mate_played", "back_rank_mate"], ["a8"], also_ok=["back_rank_weakness"],
        ),
        case(
            "smothered_played", "The knight mates a king boxed in by its own pieces.",
            chess.Board("6rk/6pp/8/6N1/8/8/8/7K w - - 0 1"), "g5f7",
            [line(None, "g5f7", mate=1)], [line(None)], "BEST", "TACTICAL",
            ["mate_played", "smothered_mate"], ["f7"],
        ),
        case(
            "royal_fork_played", "The knight forks the king and queen.",
            chess.Board("4k3/8/q7/3N4/8/8/8/4K3 w - - 0 1"), "d5c7",
            [line(320, "d5c7", "e8d7", "c7a6")],
            [line(320, "e8d7", "c7a6")], "BEST", "TACTICAL",
            ["fork"], ["e8", "a6"],
        ),
    ]

    free_piece = position("e4", "e5", "Nf3", "Qh4")
    assert free_piece.piece_at(chess.H4) == chess.Piece(chess.QUEEN, chess.BLACK)
    assert not free_piece.attackers(chess.BLACK, chess.H4)
    assert free_piece.is_capture(chess.Move.from_uci("f3h4"))
    assert replay(free_piece, ["f3h4"]).piece_at(chess.H4) == chess.Piece(chess.KNIGHT, chess.WHITE)
    assert not free_piece.is_capture(chess.Move.from_uci("b1c3"))
    cases.append(case(
        "missed_free_piece", "White develops the queenside knight instead of taking the undefended queen.",
        free_piece, "b1c3", [line(900, "f3h4"), line(40, "b1c3", "h4d8")],
        [line(40, "h4d8")], "MISS", "TACTICAL", ["missed_capture"], ["h4"],
    ))

    cases.append(case(
        "quiet_develop", "White develops a knight in an ordinary open game.",
        position("e4", "e5"), "g1f3",
        [line(35, "g1f3", "b8c6")], [line(35, "b8c6")],
        "BEST", "STATIC", [], ["f3", "e5"], ["fork", "pin", "checkmate"],
        effect_ids=["develops_piece", "attacks_piece_or_pawn"],
    ))

    defence = position(
        "b4", "Nc6", "Na3", "e6", "h4", "g6", "Rb1", "Bc5",
        "Bb2", "Kf8", "Bc1", "Ke8", "Nc4", "Na5", "Rb3", "Bxb4",
        "g3", "c5", "Rf3", "Qe7", "Bg2", "Qxh4", "Bb2", "Qd8", "Nd6+",
    )
    safe_moves = [
        move.uci() for move in defence.legal_moves
        if not mating_replies(replay(defence, [move.uci()]))
    ]
    assert safe_moves == ["e8e7"]
    assert mating_replies(replay(defence, ["e8f8"])) == ["f3f7"]
    cases.append(case(
        "only_move_defence", "Ke7 alone avoids mate in one; Kf8 permits Rxf7 mate.",
        defence, "e8f8", [line(40, "e8e7"), line(950, "e8f8", "f3f7")],
        [line(None, "f3f7", mate=1)], "BLUNDER", "TACTICAL",
        ["mate_against", "generic_mate"], ["f7"],
    ))

    cases.append(case(
        "unexplained_swing", "Synthetic score drop with a quiet, non-forcing continuation.",
        position("e4", "e5"), "a2a3",
        [line(30, "h2h3", "b8c6"), line(-270, "a2a3", "b8c6")],
        [line(-270, "b8c6")],
        "BLUNDER", "UNEXPLAINED", [], [], ["fork", "sacrifice", "checkmate"],
    ))
    opening = position("e4", "e5")
    italian = position("e4", "e5", "Nf3", "Nc6")
    castle = position("e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6")
    cases.extend([
        case("nf3_attacks_e5", "Nf3 develops and attacks the unguarded e5 pawn.",
             opening, "g1f3", [line(35, "g1f3", "g8f6")], [line(35, "g8f6")],
             "BEST", "STATIC", [], ["f3", "e5"], effect_ids=["develops_piece", "attacks_piece_or_pawn"]),
        case("italian_bishop_develops", "Bc4 brings the bishop into play.",
             italian, "f1c4", [line(30, "f1c4", "f8c5")], [line(30, "f8c5")],
             "BEST", "STATIC", [], ["c4", "f7"], effect_ids=["develops_piece", "pressure_on_weak_pawn"]),
        case("castle_kingside", "White castles after developing both kingside minor pieces.",
             castle, "e1g1", [line(40, "e1g1", "f8c5")], [line(40, "f8c5")],
             "BEST", "STATIC", [], [], effect_ids=["castles"]),
        case("a3_delays_development", "White plays a3 instead of developing Nf3.",
             opening, "a2a3", [line(35, "g1f3", "b8c6"), line(-45, "a2a3", "b8c6")], [line(-45, "b8c6")],
             "INACCURACY", "UNEXPLAINED", [], ["a3"]),
        case("ke2_loses_castling", "Ke2 forfeits castling rights.",
             opening, "e1e2", [line(35, "g1f3", "b8c6"), line(-150, "e1e2", "b8c6")], [line(-150, "b8c6")],
             "MISTAKE", "STATIC", [], ["e2", "f3"], effect_ids=["loses_castling_rights"]),
        case("nc3_blocks_c_pawn", "Nc3 develops a knight, as does the engine alternative; a shared effect cannot explain the choice.",
             position("d4", "d5"), "b1c3", [line(30, "g1f3", "g8f6"), line(0, "b1c3", "g8f6")], [line(0, "g8f6")],
             "GOOD", "UNEXPLAINED", [], ["c3"]),
    ])
    fried_liver = position("e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6", "Ng5", "d5", "exd5")
    fixture = case(
        "fried_liver_allowed", "Black allows the Fried Liver Attack after Nxd5.",
        fried_liver, "f6d5",
        [line(30, "c6a5")],
        [line(220, "g5f7", "e8f7", "d1f3", "f7e6", "b1c3", "c6b4", "e1g1")],
        "MISTAKE", "TACTICAL", ["forcing_attack"], ["f7", "f3"],
        also_ok=["sacrificial_fork", "exposed_king", "hanging_piece", "bad_exchange"],
    )
    fixture["history_uci"] = [move.uci() for move in fried_liver.move_stack]
    fixture["expect"]["named_line"] = "Fried Liver Attack"
    cases.append(fixture)
    exd4 = position("e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6", "Ng5", "d5", "exd5", "Nxd5",
                     "Nxf7", "Kxf7", "Qf3+", "Ke6", "Nc3", "Nb4", "O-O", "c6", "d4")
    fixture = case("exd4_open_efile_example", "Reported game continuation with synthetic scores.",
                   exd4, "e5d4", [line(150, "d8f6")],
                   [line(270, "c4d5", "c6d5", "f1e1", "e6d6", "c3b5")],
                   "INACCURACY", "STATIC", [], [], also_ok=["king_hunt"], effect_ids=["opens_line_to_own_king"])
    fixture["history_uci"] = [move.uci() for move in exd4.move_stack]
    fixture["expect"]["support_motif_ids"] = ["king_hunt"]
    cases.append(fixture)
    return cases


if __name__ == "__main__":
    cases = build_cases()
    CASES_PATH.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in cases),
        encoding="utf-8",
    )
