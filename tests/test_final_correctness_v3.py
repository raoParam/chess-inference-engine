"""Adversarial correctness tests for Chesslysis Backend V3 final pass."""

from __future__ import annotations

import chess

from backend.evidence.causal import detect_promotion_blockade_claim
from backend.evidence.claims import validate_claim
from backend.evidence.types import ChessClaim, CoachingPlan, EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_plan


def test_pin_distinguishes_absolute_vs_relative_and_stays_geometric_observation():
    abs_fen = "4k3/8/8/4b3/8/2P5/8/R3K3 w - - 0 1"
    # Relative pin: rook behind pawn (not king).
    rel_pin = ChessClaim(
        "pin:rel", "pin", "pins",
        {
            "pinner": {"color": "black", "piece": "bishop", "square": "e5"},
            "pinned": {"color": "white", "piece": "pawn", "square": "c3"},
            "behind": {"color": "white", "piece": "rook", "square": "a1"},
        },
        abs_fen, abs_fen, 0, 0, "played", "immediate", "OBSERVED",
        source_kind="ROOT_OBSERVATION",
    )
    ok, _ = validate_claim(rel_pin)
    assert ok
    assert rel_pin.evidence_level == "GEOMETRIC_OBSERVATION"
    assert rel_pin.provenance["pin_kind"] == "relative"

    # Absolute pin: king behind knight.
    king_pin_fen = "4k3/8/8/1b6/8/3N4/8/4K3 w - - 0 1"
    abs_pin = ChessClaim(
        "pin:abs", "pin", "pins",
        {
            "pinner": {"color": "black", "piece": "bishop", "square": "b5"},
            "pinned": {"color": "white", "piece": "knight", "square": "d3"},
            "behind": {"color": "white", "piece": "king", "square": "e1"},
        },
        king_pin_fen, king_pin_fen, 0, 0, "played", "immediate", "OBSERVED",
        source_kind="ROOT_OBSERVATION",
    )
    ok, _ = validate_claim(abs_pin)
    # b5 -> d3 -> e1 isn't collinear; use c4 -> d3 -> e2!
    assert not ok

    collinear_fen = "4k3/8/8/8/2b5/3N4/4K3/8 w - - 0 1"
    abs_pin_ok = ChessClaim(
        "pin:abs:ok", "pin", "pins",
        {
            "pinner": {"color": "black", "piece": "bishop", "square": "c4"},
            "pinned": {"color": "white", "piece": "knight", "square": "d3"},
            "behind": {"color": "white", "piece": "king", "square": "e2"},
        },
        collinear_fen, collinear_fen, 0, 0, "played", "immediate", "OBSERVED",
        source_kind="ROOT_OBSERVATION",
    )
    ok, _ = validate_claim(abs_pin_ok)
    assert ok
    assert abs_pin_ok.evidence_level == "GEOMETRIC_OBSERVATION"
    assert abs_pin_ok.provenance["pin_kind"] == "absolute"


def test_ordinary_direct_check_is_rejected_as_discovered_check():
    """Qh5+ moves the queen directly to check — NOT a discovered check."""
    root = "4k3/8/8/8/8/8/8/3QK3 w - - 0 1"
    board = chess.Board(root)
    board.push_uci("d1h5")
    assert board.is_check()
    claim = ChessClaim(
        "dc:fake", "discovered_check", "discovers_check",
        {
            "checker": {"color": "white", "piece": "queen", "square": "h5"},
            "king": {"color": "black", "piece": "king", "square": "e8"},
        },
        board.fen(), root, 1, 0, "played", "immediate", "OBSERVED",
        move_uci="d1h5", move_san="Qh5+",
        provenance={"pv": ["d1h5"]},
        source_kind="PV_REPLAY",
    )
    ok, reason = validate_claim(claim)
    assert not ok
    assert "direct check" in reason


def test_real_discovered_check_accepted_before_after():
    """Nb4+?? No: Knight on e4 vacates e-file revealing Rook e1 checking King e8."""
    root = "4k3/8/8/8/4N3/8/8/4RK2 w - - 0 1"
    board = chess.Board(root)
    board.push_uci("e4f6")
    assert board.is_check()
    claim = ChessClaim(
        "dc:real", "discovered_check", "discovers_check",
        {
            "checker": {"color": "white", "piece": "rook", "square": "e1"},
            "king": {"color": "black", "piece": "king", "square": "e8"},
        },
        board.fen(), root, 1, 0, "played", "immediate", "OBSERVED",
        move_uci="e4f6", move_san="Nf6+",
        provenance={"pv": ["e4f6"]},
        source_kind="PV_REPLAY",
    )
    ok, _ = validate_claim(claim)
    assert ok
    assert claim.evidence_level == "TACTICAL_EVENT"


def test_adequately_defended_attacked_piece_not_marked_loss_established():
    """Queen attacks e5 knight defended by d6 pawn -> SEE <= 0 -> GEOMETRIC_OBSERVATION."""
    fen = "4k3/8/3p4/4n3/8/8/4Q3/4K3 w - - 0 1"
    claim = ChessClaim(
        "hang:defended", "hanging_piece", "hangs",
        {
            "hanging": {"color": "black", "piece": "knight", "square": "e5"},
            "attacker": {"color": "white", "piece": "queen", "square": "e2"},
        },
        fen, fen, 0, 0, "played", "immediate", "OBSERVED",
        source_kind="ROOT_OBSERVATION",
    )
    ok, _ = validate_claim(claim)
    assert ok
    assert claim.evidence_level == "GEOMETRIC_OBSERVATION"
    assert claim.provenance["loss_established"] is False


def test_vulnerable_blocker_downgrades_blockade_to_supported_occupancy():
    """If the blocking rook on d8 can be profitably captured immediately, proof is SUPPORTED not PROVEN."""
    # White rook c8 attacks d8, white pawn d7 -> Black plays Rd8, which White can capture profitably!
    fen = "r5k1/3P4/8/8/8/8/8/3RK3 b - - 0 1"
    pack = EvidencePack(
        fen_before=fen,
        move_uci="g8g7",
        engine="fixture",
        depth_reached=16,
        before_lines=[Line(100, None, 16, ["a8d8"])],
        after_lines=[Line(300, None, 16, [])],
    )
    # Use a bishop capturing Rd8 profitably (rook=5 vs bishop=3 -> SEE > 0).
    fen_vuln = "r5k1/3P4/1b6/8/8/8/8/4K3 b - - 0 1"
    # Black rook on a8, White bishop? Make it White bishop on b6 attacking d8.
    fen_vuln = "r5k1/3P4/1B6/8/8/8/8/4K3 b - - 0 1"
    pack_vuln = EvidencePack(
        fen_before=fen_vuln,
        move_uci="g8g7",
        engine="fixture",
        depth_reached=16,
        before_lines=[Line(100, None, 16, ["a8d8"])],
        after_lines=[Line(300, None, 16, [])],
    )
    claim = detect_promotion_blockade_claim(verify_pack(pack_vuln))
    assert claim is not None
    assert claim.provenance["blocker_vulnerable"] is True
    assert claim.provenance["blockade_level"] == "OCCUPIES_PROMOTION_SQUARE"
    assert claim.causal_proof_status == "SUPPORTED"
    assert claim.provenance["neutralizes_all_lines"] is False


def test_unverified_primary_claim_cannot_drive_tactical_rendering():
    """Compose must refuse DIRECT_TACTIC / MISSED_DEFENSE when primary_claim is unvalidated."""
    fen = "r5k1/3P1b2/8/2R5/8/8/8/4K3 b - - 0 33"
    unverified = ChessClaim(
        "fake:1", "blocks_promotion", "blocks_promotion", {},
        fen, fen, 1, 0, "best", "immediate", "PREVENTED",
        validated=False, validation_status="REJECTED",
        fact="UNVERIFIED FACT THAT MUST NOT LEAK",
    )
    plan = CoachingPlan(
        plan_id="plan:unverified",
        primary_claim=unverified,
        supporting_claims=[],
        causal_comparison=None,
        preferred_san="Rd8",
        proof_line_san=["Kg7"],
        evidence_status="FULL",
        limitations=[],
        classification="INACCURACY",
        mover="black",
        played_san="Kg7",
        render_strategy="MISSED_DEFENSE",
    )
    out = compose_from_plan(plan)
    assert out["headline"] == "This move needs a closer look"
    assert "UNVERIFIED FACT THAT MUST NOT LEAK" not in out["because"]


def test_skewer_does_not_claim_material_gain():
    fen = "4k3/4q3/8/8/8/8/4R3/4K3 w - - 0 1"
    claim = ChessClaim(
        "sk:1", "skewer", "skewers",
        {
            "slider": {"color": "white", "piece": "rook", "square": "e2"},
            "front": {"color": "black", "piece": "queen", "square": "e7"},
            "behind": {"color": "black", "piece": "king", "square": "e8"},
        },
        fen, fen, 0, 0, "played", "immediate", "OBSERVED",
        source_kind="ROOT_OBSERVATION",
    )
    ok, _ = validate_claim(claim)
    assert ok
    assert claim.evidence_level == "GEOMETRIC_OBSERVATION"
    assert claim.provenance["material_gain_proven"] is False
