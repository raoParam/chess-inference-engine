import chess
import pytest

from backend.evidence.motifs.mates import EDGE_EXAMPLES, SHAPES, classify_mate
from scripts.golden_report import cases, verified_case
from backend.evidence.motifs.registry import run_all


@pytest.mark.parametrize("pattern,fen", [(p, f) for p, f, _ in SHAPES] + list(EDGE_EXAMPLES.items()))
def test_mate_pattern_positive_and_negative(pattern, fen):
    board = chess.Board(fen)
    assert board.is_valid()
    assert board.is_checkmate()
    assert classify_mate(board) == pattern
    assert classify_mate(board.mirror()) == pattern
    assert classify_mate(chess.Board()) is None


def test_mate_pattern_verified_replay():
    case = next(case for case in cases() if case["id"] == "legal_mate_allowed")
    result = next(item for item in run_all(verified_case(case)) if item.motif_id == "legal_mate")
    assert result.certainty == 1
    assert result.roles["sacrifice_chain"][-1]["san"] == "Nd5#"
    assert result.works_because
