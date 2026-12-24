"""Counterfactual predicate and causality tests (Correction 2)."""

from __future__ import annotations

import chess

from backend.evidence.causal import (
    compare_branches,
    detect_promotion_blockade_claim,
    is_square_blockaded,
)
from backend.evidence.types import ChessClaim, EvidencePack, Line, VerifiedPack
from backend.evidence.verify import verify_pack


def test_kg7_vs_rd8_produces_proven_blockade_with_proof_record():
    """Rd8 directly creates a d8 blockade absent at root and after Kg7."""
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    pack = EvidencePack(
        fen_before=fen,
        move_uci="g8g7",
        engine="fixture",
        depth_reached=16,
        before_lines=[
            Line(80, None, 16, ["a8d8"]),
            Line(350, None, 16, ["g8g7", "c5c8", "a8a7", "d7d8q", "f7d8", "c8d8"]),
        ],
        after_lines=[Line(350, None, 16, ["c5c8", "a8a7", "d7d8q", "f7d8", "c8d8"])],
    )
    verified = verify_pack(pack)
    claim = detect_promotion_blockade_claim(verified)
    assert claim is not None
    assert claim.validated is True
    assert claim.assertion_kind == "CAUSAL_EXPLANATION"
    assert claim.causal_proof_status == "PROVEN"
    assert claim.causal_proof is not None
    assert claim.causal_proof.root_result is False
    assert claim.causal_proof.played_after_result is False
    assert claim.causal_proof.best_after_result is True
    assert claim.causal_proof.root_delta == "CREATED_BY_MOVE"


def test_blockade_negative_when_pawn_not_on_penultimate_rank():
    fen = "r5k1/8/3P4/2R5/8/8/8/4K3 b - - 0 33"
    pack = EvidencePack(
        fen_before=fen,
        move_uci="g8g7",
        engine="fixture",
        depth_reached=16,
        before_lines=[Line(0, None, 16, ["a8d8"])],
        after_lines=[Line(0, None, 16, [])],
    )
    assert detect_promotion_blockade_claim(verify_pack(pack)) is None


def test_blockade_negative_when_played_move_also_blockades():
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    pack = EvidencePack(
        fen_before=fen,
        move_uci="a8d8",
        engine="fixture",
        depth_reached=16,
        before_lines=[Line(80, None, 16, ["a8d8"])],
        after_lines=[Line(80, None, 16, [])],
    )
    assert detect_promotion_blockade_claim(verify_pack(pack)) is None


def test_blockade_negative_when_best_pv_missing():
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    pack = EvidencePack(
        fen_before=fen,
        move_uci="g8g7",
        engine="fixture",
        depth_reached=16,
        before_lines=[],
        after_lines=[Line(350, None, 16, [])],
    )
    assert detect_promotion_blockade_claim(verify_pack(pack)) is None


def test_delayed_event_is_not_promoted_to_proven_causation():
    """Changing event ply_index >= 2 must NOT auto-mark a claim PROVEN."""
    fen = "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1"
    verified = VerifiedPack(
        pack=EvidencePack(fen, "e1e2", "fixture", 14, [Line(0, None, 14, ["e1d2"])], [Line(0, None, 14, [])]),
        played_line=["e1e2"],
        best_line=["e1d2"],
        reply_line=[],
        warnings=[],
        confidence=1.0,
    )
    roles = {
        "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
        "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
        "behind": {"color": "white", "piece": "rook", "square": "a1"},
    }
    delayed = ChessClaim(
        "pin:delayed", "pin", "pins", roles, fen, fen, 3, 2,
        "played", "delayed", "OBSERVED",
        validated=True, validation_status="VERIFIED",
    )
    compared, _ = compare_branches(verified, [delayed])
    assert compared[0].causal_proof_status != "PROVEN"
    assert compared[0].assertion_kind == "COUNTERFACTUAL"
    assert compared[0].causal_proof_status == "SUPPORTED"


def test_is_square_blockaded_predicate():
    board = chess.Board("3r2k1/3P4/8/8/8/8/8/4K3 b - - 0 1")
    assert is_square_blockaded(board, chess.D8, chess.BLACK) is True
    assert is_square_blockaded(board, chess.D8, chess.WHITE) is False
    assert is_square_blockaded(board, chess.E8, chess.BLACK) is False
