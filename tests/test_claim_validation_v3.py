"""Comprehensive fail-closed claim validation tests (Correction 1)."""

from __future__ import annotations

import chess
import pytest

from backend.evidence.claims import RELATION_VALIDATORS, validate_claim
from backend.evidence.types import ChessClaim


def _make_root_claim(relation: str, fen: str, roles: dict, *, source_kind: str = "ROOT_OBSERVATION") -> ChessClaim:
    return ChessClaim(
        claim_id=f"test:{relation}",
        kind=relation,
        relation=relation,
        roles=roles,
        event_fen=fen,
        root_fen=fen,
        position_index=0,
        ply_index=0,
        line="played",
        temporal_scope="immediate",
        causal_role="OBSERVED",
        source_kind=source_kind,  # type: ignore[arg-type]
    )


def test_unsupported_relation_fails_closed_even_if_previously_validated():
    fen = chess.STARTING_FEN
    claim = _make_root_claim(
        "made_up_motif",
        fen,
        {"king": {"color": "white", "piece": "king", "square": "e1"}},
    )
    # Simulate stale validated=True before re-validation.
    claim.validated = True
    claim.validation_status = "VERIFIED"
    ok, reason = validate_claim(claim)
    assert not ok
    assert claim.validated is False
    assert claim.validation_status == "REJECTED"
    assert "unsupported relation" in reason


def test_malformed_role_entry_is_rejected_not_skipped():
    fen = "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1"
    claim = _make_root_claim(
        "pins",
        fen,
        {
            "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
            "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
            "behind": {"color": "white", "piece": "rook", "square": "a1"},
            "extra_bad": "not-a-dict",  # type: ignore[dict-item]
        },
    )
    ok, reason = validate_claim(claim)
    assert not ok
    assert "malformed role" in reason


def test_invalid_event_fen_rejected():
    claim = _make_root_claim("pins", "8/8/8/8/8/8/8/8 w - - 0 1", {})
    ok, reason = validate_claim(claim)
    assert not ok
    assert "invalid" in reason


def test_root_observation_with_mismatched_event_fen_rejected():
    root = "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1"
    other = "4k3/8/8/4b3/8/2P5/8/R2K4 w - - 0 1"
    claim = _make_root_claim(
        "pins",
        root,
        {
            "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
            "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
            "behind": {"color": "white", "piece": "rook", "square": "a1"},
        },
    )
    claim.event_fen = other
    ok, reason = validate_claim(claim)
    assert not ok
    assert "differs from root_fen" in reason


@pytest.mark.parametrize(
    "relation,fen,roles,expected",
    [
        # pins: valid + reversed + extra blocker
        (
            "pins",
            "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1",
            {
                "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
                "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
                "behind": {"color": "white", "piece": "rook", "square": "a1"},
            },
            True,
        ),
        (
            "pins",
            "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1",
            {
                "pinner": {"color": "white", "piece": "rook", "square": "a1"},
                "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
                "behind": {"color": "black", "piece": "bishop", "square": "e5"},
            },
            False,
        ),
        (
            "pins",
            "4k3/8/8/4b3/3P4/2P5/8/R3K3 w - - 0 1",
            {
                "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
                "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
                "behind": {"color": "white", "piece": "rook", "square": "a1"},
            },
            False,
        ),
        # forks: valid + missing target attack
        (
            "forks",
            "r3k3/8/3N4/8/8/8/8/4K3 w - - 0 1",
            {
                "forker": {"color": "white", "piece": "knight", "square": "d6"},
                "target_0": {"color": "black", "piece": "king", "square": "e8"},
                "target_1": {"color": "black", "piece": "rook", "square": "a8"},
            },
            False,  # knight on d6 does not attack a8
        ),
        (
            "forks",
            "r3k3/8/2N5/8/8/8/8/4K3 w - - 0 1",
            {
                "forker": {"color": "white", "piece": "knight", "square": "c6"},
                "target_0": {"color": "black", "piece": "king", "square": "e8"},
                "target_1": {"color": "black", "piece": "rook", "square": "a8"},
            },
            False,  # c6 knight does not attack a8
        ),
        (
            "forks",
            "r3k3/8/3N4/8/8/8/8/4K3 b - - 0 1",
            {
                "forker": {"color": "white", "piece": "knight", "square": "d6"},
                "target_0": {"color": "black", "piece": "king", "square": "e8"},
                "target_1": {"color": "black", "piece": "rook", "square": "a8"},
            },
            False,
        ),
        (
            "forks",
            "4k3/2r5/8/3N4/8/8/8/4K3 w - - 0 1",
            {
                "forker": {"color": "white", "piece": "knight", "square": "d5"},
                "target_0": {"color": "black", "piece": "king", "square": "e8"},
                "target_1": {"color": "black", "piece": "rook", "square": "c7"},
            },
            False,  # d5 attacks e7/f6/f4/e3/c3/b4/b6/c7
        ),
        (
            "forks",
            "4r1k1/8/5N2/8/8/8/8/6K1 b - - 0 1",
            {
                "forker": {"color": "white", "piece": "knight", "square": "f6"},
                "target_0": {"color": "black", "piece": "king", "square": "g8"},
                "target_1": {"color": "black", "piece": "rook", "square": "e8"},
            },
            True,
        ),
        # skewers: valid + wrong piece order / missing blocker
        (
            "skewers",
            "4k3/4q3/8/8/8/8/4R3/4K3 w - - 0 1",
            {
                "slider": {"color": "white", "piece": "rook", "square": "e2"},
                "front": {"color": "black", "piece": "queen", "square": "e7"},
                "behind": {"color": "black", "piece": "king", "square": "e8"},
            },
            True,
        ),
        (
            "skewers",
            "4k3/4q3/8/8/8/8/4R3/4K3 w - - 0 1",
            {
                "slider": {"color": "white", "piece": "rook", "square": "e2"},
                "front": {"color": "black", "piece": "king", "square": "e8"},
                "behind": {"color": "black", "piece": "queen", "square": "e7"},
            },
            False,
        ),
        # blocks_promotion: valid + wrong file + wrong rank
        (
            "blocks_promotion",
            "3r2k1/3P4/8/8/8/8/8/4K3 b - - 0 1",
            {
                "blocker": {"color": "black", "piece": "rook", "square": "d8"},
                "pawn": {"color": "white", "piece": "pawn", "square": "d7"},
            },
            True,
        ),
        (
            "blocks_promotion",
            "2r3k1/3P4/8/8/8/8/8/4K3 b - - 0 1",
            {
                "blocker": {"color": "black", "piece": "rook", "square": "c8"},
                "pawn": {"color": "white", "piece": "pawn", "square": "d7"},
            },
            False,
        ),
        (
            "blocks_promotion",
            "3r2k1/8/3P4/8/8/8/8/4K3 b - - 0 1",
            {
                "blocker": {"color": "black", "piece": "rook", "square": "d8"},
                "pawn": {"color": "white", "piece": "pawn", "square": "d6"},
            },
            False,
        ),
        # mates: valid + non-mate board
        (
            "mates",
            "5rk1/5ppp/8/8/8/8/8/R3K2R w - - 0 1",
            {
                "king": {"color": "black", "piece": "king", "square": "g8"},
                "checker": {"color": "white", "piece": "rook", "square": "a1"},
            },
            False,
        ),
        (
            "mates",
            "R5k1/5ppp/8/8/8/8/8/4K3 b - - 0 1",
            {
                "king": {"color": "black", "piece": "king", "square": "g8"},
                "checker": {"color": "white", "piece": "rook", "square": "a8"},
            },
            True,
        ),
        # hangs: valid + same color rejected
        (
            "hangs",
            "4k3/8/8/8/4n3/8/4Q3/4K3 w - - 0 1",
            {
                "hanging": {"color": "black", "piece": "knight", "square": "e4"},
                "attacker": {"color": "white", "piece": "queen", "square": "e2"},
            },
            True,
        ),
        (
            "hangs",
            "4k3/8/8/8/4n3/8/4Q3/4K3 w - - 0 1",
            {
                "hanging": {"color": "white", "piece": "king", "square": "e1"},
                "attacker": {"color": "white", "piece": "queen", "square": "e2"},
            },
            False,
        ),
    ],
)
def test_relation_validators_positive_and_negative(relation, fen, roles, expected):
    assert relation in RELATION_VALIDATORS
    claim = _make_root_claim(relation, fen, roles)
    ok, _ = validate_claim(claim)
    assert ok is expected
    assert claim.validated is expected
    assert claim.validation_status == ("VERIFIED" if expected else "REJECTED")
