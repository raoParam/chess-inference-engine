"""Validate the independent golden fixture contract and all legal move lines."""

import json
from pathlib import Path

import chess
import pytest

CASES = [
    json.loads(line)
    for line in (Path(__file__).parent / "golden" / "cases.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]


def validate_pv(board: chess.Board, item: dict):
    assert set(item) == {"cp", "mate", "depth", "pv"}
    assert item["cp"] is None or type(item["cp"]) is int
    assert item["mate"] is None or type(item["mate"]) is int
    assert item["cp"] is None or item["mate"] is None
    assert type(item["depth"]) is int and item["depth"] >= 0
    assert isinstance(item["pv"], list) and len(item["pv"]) <= 12
    for uci in item["pv"]:
        board.push_uci(uci)
    if item["mate"] is not None:
        assert board.is_checkmate()
        assert board.turn != (item["mate"] > 0)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_golden_case_valid(case):
    assert set(case) - {"history_uci"} == {
        "id", "description", "fen_before", "move_uci", "before_lines",
        "after_lines", "threat", "classification_expected", "expect",
    }
    for field in ("id", "description", "fen_before", "move_uci", "classification_expected"):
        assert isinstance(case[field], str) and case[field]
    board = chess.Board(case["fen_before"])
    assert board.is_valid()
    if "history_uci" in case:
        root = chess.Board()
        for uci in case["history_uci"]:
            root.push_uci(uci)
        assert root.fen() == board.fen()
    played = board.copy()
    played.push_uci(case["move_uci"])
    assert 1 <= len(case["before_lines"]) <= 3
    assert 1 <= len(case["after_lines"]) <= 2
    for root, lines in ((board, case["before_lines"]), (played, case["after_lines"])):
        for item in lines:
            validate_pv(root.copy(), item)
    if case["threat"] is not None:
        threat = case["threat"]
        assert set(threat) == {"fen", "line"}
        threat_board = chess.Board(threat["fen"])
        assert threat_board.is_valid()
        validate_pv(threat_board, threat["line"])
    expected = case["expect"]
    required = {"story_type", "motif_ids", "must_mention_squares", "must_not_mention"}
    assert required <= set(expected) <= required | {"also_ok", "effect_ids", "named_line", "support_motif_ids"}
    assert expected["story_type"] in {"TACTICAL", "STATIC", "UNEXPLAINED", "NONE"}
    for name in ("motif_ids", "must_mention_squares", "must_not_mention"):
        assert isinstance(expected[name], list)
        assert all(isinstance(value, str) for value in expected[name])
    if "also_ok" in expected:
        assert isinstance(expected["also_ok"], list)
        assert all(isinstance(value, str) for value in expected["also_ok"])
    assert all(square in chess.SQUARE_NAMES for square in expected["must_mention_squares"])


def test_golden_seed_ids_unique_and_present():
    identifiers = [case["id"] for case in CASES]
    assert len(identifiers) == len(set(identifiers))
    assert {
        "scholar_mate_allowed", "legal_mate_allowed", "queen_hangs",
        "back_rank_played", "smothered_played", "royal_fork_played",
        "missed_free_piece", "quiet_develop", "only_move_defence", "unexplained_swing",
    } <= set(identifiers)


def test_only_move_defence_best_move_alone_prevents_mate_in_one():
    case = next(case for case in CASES if case["id"] == "only_move_defence")
    root = chess.Board(case["fen_before"])
    safe = []
    for move in list(root.legal_moves):
        root.push(move)
        mating_replies = []
        for reply in list(root.legal_moves):
            root.push(reply)
            if root.is_checkmate():
                mating_replies.append(reply.uci())
            root.pop()
        root.pop()
        if not mating_replies:
            safe.append(move.uci())
    first, second = case["before_lines"][:2]
    assert safe == [first["pv"][0]]
    assert case["move_uci"] == second["pv"][0]
    assert abs(first["cp"] - second["cp"]) >= 300


def test_golden_optional_motif_is_accepted(capsys):
    from scripts.golden_report import motif_report

    queen = next(case for case in CASES if case["id"] == "queen_hangs")
    assert queen["expect"]["also_ok"] == ["bad_exchange"]
    motif_report()
    row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("queen_hangs |"))
    assert row == "queen_hangs | hanging_piece | bad_exchange, hanging_piece | OK"


def test_quality_report_distinguishes_covered_and_uncovered_motifs(capsys):
    from scripts.golden_report import motif_report, story_report

    assert story_report()
    assert motif_report()
    output = capsys.readouterr().out
    assert f"Golden stories: {len(CASES)}/{len(CASES)} passed" in output
    assert "fork | 1 | 1 | 0 | 0 | 0 | PASS" in output
    assert "pin | 0 | 0 | 0 | 0 | 0 | NOT COVERED" in output
