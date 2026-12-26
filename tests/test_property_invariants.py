"""Property-based invariant tests for Chesslysis evidence verification.

Uses Hypothesis (dev/test dependency only, never required at runtime) with
deterministic seeds (`derandomize=True`) so failures are 100% reproducible.
"""

from __future__ import annotations

import chess
from hypothesis import given, settings, strategies as st

from backend.evidence.claims import claim_signature, motif_to_claim, validate_claim
from backend.evidence.motifs.base import prior_move_from_history
from backend.evidence.timeline import MATERIAL_VALUES, material_balance, replay
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack


def _legal_line_strategy(min_len: int = 1, max_len: int = 6):
    """Generate a legal move sequence from the standard starting position."""
    @st.composite
    def _build(draw):
        board = chess.Board()
        length = draw(st.integers(min_value=min_len, max_value=max_len))
        moves: list[str] = []
        for _ in range(length):
            legal = sorted(m.uci() for m in board.legal_moves)
            if not legal:
                break
            chosen = draw(st.sampled_from(legal))
            moves.append(chosen)
            board.push_uci(chosen)
        return moves

    return _build()


@settings(max_examples=50, derandomize=True, deadline=None)
@given(moves=_legal_line_strategy(min_len=2, max_len=6))
def test_invariant_verified_pv_is_always_legal_and_coherent(moves: list[str]):
    """Every move in verified.played_line and verified.best_line must be strictly legal."""
    fen = chess.Board().fen()
    pack = EvidencePack(
        fen,
        moves[0],
        "client",
        10,
        [Line(0, None, 10, moves)],
        [Line(0, None, 10, moves[1:])],
    )
    verified = verify_pack(pack)
    for line in (verified.played_line, verified.best_line):
        board = chess.Board(fen)
        for uci in line:
            mv = chess.Move.from_uci(uci)
            assert mv in board.legal_moves
            board.push(mv)


@settings(max_examples=50, derandomize=True, deadline=None)
@given(moves=_legal_line_strategy(min_len=1, max_len=8))
def test_invariant_capture_material_accounting_matches_board_balance(moves: list[str]):
    """replay().plies[-1].material_after must always match exact board material_balance()."""
    start = chess.Board()
    tl = replay(start.fen(), moves)
    assert len(tl.plies) == len(moves)
    board = start.copy()
    for ply in tl.plies:
        mv = chess.Move.from_uci(ply.uci)
        expected_cap = board.piece_at(mv.to_square)
        if board.is_en_passant(mv):
            assert ply.captured == "pawn"
        elif expected_cap is not None:
            assert ply.captured == chess.piece_name(expected_cap.piece_type)
        else:
            assert ply.captured is None
        board.push(mv)
        assert ply.material_after == material_balance(board, chess.WHITE)


@settings(max_examples=50, derandomize=True, deadline=None)
@given(moves=_legal_line_strategy(min_len=2, max_len=6))
def test_invariant_contradictory_mate_score_is_stripped(moves: list[str]):
    """A mate-in-1 claim whose PV does not deliver mate and contradicts cp must be stripped."""
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)
    if board.is_checkmate():
        return
    # Contradictory sign: mate=+1 (White wins) with cp=-500 (Black winning).
    pack = EvidencePack(
        chess.Board().fen(),
        moves[0],
        "client",
        10,
        [Line(-500, 1, 10, moves)],
        [Line(0, None, 10, moves[1:])],
    )
    verified = verify_pack(pack)
    assert verified.pack.before_lines[0].mate is None
    assert "mate_unverified:before_lines[0]" in verified.warnings


@settings(max_examples=50, derandomize=True, deadline=None)
@given(garbage=st.lists(st.text(min_size=0, max_size=6), min_size=0, max_size=5))
def test_invariant_invalid_history_fails_closed(garbage: list[str]):
    """Random/malformed/mismatched history_uci must never crash or pass prior-move verification."""
    fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    res = prior_move_from_history(garbage, fen)
    if garbage == ["e2e4"]:
        assert res is not None
    else:
        assert res is None
