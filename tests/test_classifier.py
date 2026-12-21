"""Unit tests for the Move Classifier.

Layer: Testing
Responsibility: Validates that classifier.py correctly classifies moves into
BRILLIANT, GREAT, BEST, EXCELLENT, GOOD, BOOK, INACCURACY, MISS, MISTAKE, and BLUNDER
using expected-points (win probability) based thresholds.
"""

import math
import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.engine.position_delta import compute_position_delta
from backend.inference.classifier import (
    apply_miss_labels,
    classify_move,
    expected_points,
    get_best_move_explanation,
    is_minor_or_major_sacrifice,
)
import chess
from backend.models import (
    ConceptMatch,
    MoveAnalysisSchema,
    PositionDelta,
    PositionDeltaSchema,
    StockfishResult,
)


def _make_dummy_move(
    move_san: str,
    color: str,
    classification: str,
    eval_before: float,
    eval_after: float,
    ep_loss: float = 0.0,
) -> MoveAnalysisSchema:
    delta_schema = PositionDeltaSchema(
        move_uci=move_san.lower(),
        move_san=move_san,
        color=color,
        piece_moved="pawn",
        from_square="e2",
        to_square="e4",
    )
    return MoveAnalysisSchema(
        move_san=move_san,
        move_uci=move_san.lower(),
        classification=classification,
        eval_before=eval_before,
        eval_after=eval_after,
        eval_delta=eval_after - eval_before if color == "white" else eval_before - eval_after,
        ep_loss=ep_loss,
        best_move=move_san,
        best_move_explanation="",
        continuation=[],
        position_delta=delta_schema,
        concepts_matched=[],
        reasoning_chain=[],
        explanation="test explanation",
        lesson="test lesson",
        explanation_source="template",
        player_level="intermediate",
    )


class TestExpectedPoints(unittest.TestCase):
    """Tests expected_points (win probability) calculation."""

    def test_mate_scores_white_and_black(self) -> None:
        """Tests that mate scores (abs >= 899) return 1.0 or 0.0 for the mover."""
        # White mover
        self.assertEqual(expected_points(999.0, mover_is_white=True), 1.0)
        self.assertEqual(expected_points(-999.0, mover_is_white=True), 0.0)
        self.assertEqual(expected_points(900.0, mover_is_white=True), 1.0)
        self.assertEqual(expected_points(-900.0, mover_is_white=True), 0.0)

        # Black mover
        self.assertEqual(expected_points(-999.0, mover_is_white=False), 1.0)
        self.assertEqual(expected_points(999.0, mover_is_white=False), 0.0)
        self.assertEqual(expected_points(-900.0, mover_is_white=False), 1.0)
        self.assertEqual(expected_points(900.0, mover_is_white=False), 0.0)

    def test_black_mover_perspective(self) -> None:
        """Tests that Black mover has high win prob when White eval is negative."""
        # -2.0 pawns is winning for Black
        ep_black_winning = expected_points(-2.0, mover_is_white=False)
        self.assertGreater(ep_black_winning, 0.65)

        # +2.0 pawns is losing for Black
        ep_black_losing = expected_points(+2.0, mover_is_white=False)
        self.assertLess(ep_black_losing, 0.35)

        # Symmetry: White with +2.0 should equal Black with -2.0
        ep_white_winning = expected_points(+2.0, mover_is_white=True)
        self.assertAlmostEqual(ep_black_winning, ep_white_winning, places=5)

    def test_expected_points_clamping(self) -> None:
        """Tests that centipawn clamping to [-1000, 1000] prevents overflow."""
        ep_high = expected_points(50.0, mover_is_white=True)
        ep_low = expected_points(-50.0, mover_is_white=True)
        self.assertLess(ep_high, 1.0)
        self.assertGreater(ep_high, 0.95)
        self.assertGreater(ep_low, 0.0)
        self.assertLess(ep_low, 0.05)


class TestClassifierLabels(unittest.TestCase):
    """Test suite verifying each label with fabricated evaluations."""

    def setUp(self) -> None:
        self.fen_start = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        self.delta_white = compute_position_delta(self.fen_start, "g1f3")

    def test_label_book(self) -> None:
        """Tests that BOOK move returns BOOK label unchanged."""
        delta = compute_position_delta(self.fen_start, "g1f3")
        delta.move_san = "BOOK"
        sf_before = StockfishResult(eval=0.3, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=0.3, best_move="b8c6", pv=["b8c6"], depth=20)

        label, reason = classify_move(delta, [], sf_before, sf_after)
        self.assertEqual(label, "BOOK")
        self.assertIn("opening theory", reason)

    def test_same_search_candidate_scores_avoid_false_inaccuracy(self) -> None:
        before = StockfishResult(eval=0.3, best_move="d2d4", pv=["d2d4"], depth=20,
                                 candidate_evals={"g1f3": 0.25})
        after = StockfishResult(eval=-1.0, best_move="b8c6", pv=["b8c6"], depth=12)
        self.assertEqual(classify_move(self.delta_white, [], before, after)[0], "EXCELLENT")

    def test_expected_points_rating_calibration(self) -> None:
        self.assertLess(expected_points(2.0, True, 800), expected_points(2.0, True, 2400))
        self.assertEqual(expected_points(0.0, False, 800), 0.5)

    def test_label_brilliant_sacrifice(self) -> None:
        """Tests that a sound sacrifice with sacrifice_points >= 2 yields BRILLIANT for beginner."""
        # Italian game position where Bxf7+ sacrifices bishop for pawn
        fen = "r1bqk2r/pppp1ppp/2n5/4p3/2B1n3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 0 1"
        delta = compute_position_delta(fen, "c4f7")
        # White sacrifices bishop on f7, Black replies Kxf7 (net White down 2 pawns)
        sf_before = StockfishResult(eval=+0.3, best_move="c4f7", pv=["c4f7"], depth=20)
        sf_after = StockfishResult(eval=+0.4, best_move="e8f7", pv=["e8f7"], depth=20)

        label, reason = classify_move(delta, [], sf_before, sf_after, fen_before=fen, player_level="beginner")
        self.assertEqual(label, "BRILLIANT")
        self.assertIn("Extraordinary piece sacrifice", reason)

    def test_brilliant_sac_accepted(self) -> None:
        """Tests brilliant piece sacrifice (net down >= 3) accepted for intermediate level."""
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        delta = compute_position_delta(fen, "f3g5")
        sf_before = StockfishResult(eval=+0.3, best_move="f3g5", pv=["f3g5"], depth=20)
        sf_after = StockfishResult(eval=+0.4, best_move="d8g5", pv=["d8g5"], depth=20)

        label, reason = classify_move(delta, [], sf_before, sf_after, fen_before=fen, player_level="intermediate")
        self.assertEqual(label, "BRILLIANT")
        self.assertIn("Extraordinary piece sacrifice", reason)

    def test_brilliant_rejected_when_already_winning(self) -> None:
        """Tests brilliant piece sacrifice rejected when mover EP before >= 0.90."""
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        delta = compute_position_delta(fen, "f3g5")
        # eval=+8.5 pawns -> EP before ~ 0.958 >= 0.90
        sf_before = StockfishResult(eval=+8.5, best_move="f3g5", pv=["f3g5"], depth=20)
        sf_after = StockfishResult(eval=+8.5, best_move="d8g5", pv=["d8g5"], depth=20)

        label, _ = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertNotEqual(label, "BRILLIANT")
        self.assertEqual(label, "BEST")

    def test_brilliant_rejected_when_ep_after_low(self) -> None:
        """Tests brilliant rejected when mover EP after the move < 0.45."""
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        delta = compute_position_delta(fen, "f3g5")
        # eval=-1.0 pawns -> EP after ~ 0.409 < 0.45
        sf_before = StockfishResult(eval=-1.0, best_move="f3g5", pv=["f3g5"], depth=20)
        sf_after = StockfishResult(eval=-1.0, best_move="d8g5", pv=["d8g5"], depth=20)

        label, _ = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertNotEqual(label, "BRILLIANT")
        self.assertEqual(label, "BEST")

    def test_great_only_move_accepted(self) -> None:
        """Tests that top move with second-best eval gap >= 0.15 and EP before < 0.95 yields GREAT."""
        sf_before = StockfishResult(
            eval=+1.5,
            best_move="Nf3",
            pv=["Nf3"],
            depth=20,
            alt_evals=[-0.5],
        )
        sf_after = StockfishResult(eval=+1.5, best_move="b8c6", pv=["b8c6"], depth=20)

        label, reason = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "GREAT")
        self.assertIn("only move", reason)

    def test_great_rejected_when_already_winning(self) -> None:
        """Tests great only-move rejected when mover EP before >= 0.95."""
        # eval=+8.5 pawns -> EP before ~ 0.958 >= 0.95
        sf_before = StockfishResult(
            eval=+8.5,
            best_move="Nf3",
            pv=["Nf3"],
            depth=20,
            alt_evals=[-0.5],
        )
        sf_after = StockfishResult(eval=+8.5, best_move="b8c6", pv=["b8c6"], depth=20)

        label, _ = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertNotEqual(label, "GREAT")
        self.assertEqual(label, "BEST")

    def test_recapture_never_brilliant_or_great(self) -> None:
        """Tests that a plain recapture is never labeled BRILLIANT or GREAT."""
        # Brilliant candidate with is_recapture=True
        fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
        delta_sac = compute_position_delta(fen, "f3g5")
        sf_before_sac = StockfishResult(eval=+0.3, best_move="f3g5", pv=["f3g5"], depth=20)
        sf_after_sac = StockfishResult(eval=+0.4, best_move="d8g5", pv=["d8g5"], depth=20)

        label_sac, _ = classify_move(delta_sac, [], sf_before_sac, sf_after_sac, fen_before=fen, is_recapture=True)
        self.assertNotEqual(label_sac, "BRILLIANT")

        # Great candidate with is_recapture=True
        sf_before_great = StockfishResult(
            eval=+1.5,
            best_move="Nf3",
            pv=["Nf3"],
            depth=20,
            alt_evals=[-0.5],
        )
        sf_after_great = StockfishResult(eval=+1.5, best_move="b8c6", pv=["b8c6"], depth=20)

        label_great, _ = classify_move(self.delta_white, [], sf_before_great, sf_after_great, is_recapture=True)
        self.assertNotEqual(label_great, "GREAT")
        self.assertEqual(label_great, "BEST")

    def test_label_great_only_move(self) -> None:
        """Tests that top move with second-best eval gap >= 0.15 yields GREAT."""
        # White plays Nf3 (best move), second best line is much worse
        sf_before = StockfishResult(
            eval=+1.5,
            best_move="Nf3",
            pv=["Nf3"],
            depth=20,
            alt_evals=[-0.5],  # Gap in EP: ~0.635 - 0.454 = 0.181 >= 0.15
        )
        sf_after = StockfishResult(eval=+1.5, best_move="b8c6", pv=["b8c6"], depth=20)

        label, reason = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "GREAT")
        self.assertIn("only move", reason)

    def test_great_edge_alt_evals_gap(self) -> None:
        """Tests that GREAT requires alt_evals to be present and gap >= 0.15."""
        # Case A: second-best gap is small (< 0.15) -> returns BEST
        sf_before_small_gap = StockfishResult(
            eval=+1.5,
            best_move="Nf3",
            pv=["Nf3"],
            depth=20,
            alt_evals=[+1.3],  # Gap in EP: ~0.635 - 0.618 = 0.017 < 0.15
        )
        sf_after = StockfishResult(eval=+1.5, best_move="b8c6", pv=["b8c6"], depth=20)
        label, _ = classify_move(self.delta_white, [], sf_before_small_gap, sf_after)
        self.assertEqual(label, "BEST")

        # Case B: alt_evals is empty -> returns BEST, never GREAT
        sf_before_no_alt = StockfishResult(
            eval=+1.5,
            best_move="Nf3",
            pv=["Nf3"],
            depth=20,
            alt_evals=[],
        )
        label, _ = classify_move(self.delta_white, [], sf_before_no_alt, sf_after)
        self.assertEqual(label, "BEST")

    def test_label_best(self) -> None:
        """Tests that matching the engine's best move yields BEST when not GREAT."""
        sf_before = StockfishResult(eval=+0.3, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=+0.3, best_move="b8c6", pv=["b8c6"], depth=20)

        label, reason = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "BEST")
        self.assertIn("top choice", reason)

    def test_label_excellent(self) -> None:
        """Tests that a non-best move with loss < 0.02 yields EXCELLENT."""
        # Played move is Nf3, but engine best move was d4
        sf_before = StockfishResult(eval=0.0, best_move="d2d4", pv=["d2d4"], depth=20)
        # loss = EP(0.0) - EP(-0.05) = 0.5000 - 0.4954 = 0.0046 < 0.02
        sf_after = StockfishResult(eval=-0.05, best_move="b8c6", pv=["b8c6"], depth=20)

        label, _ = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "EXCELLENT")

    def test_label_good(self) -> None:
        """Tests that a non-best move with 0.02 <= loss < 0.05 yields GOOD."""
        sf_before = StockfishResult(eval=0.0, best_move="d2d4", pv=["d2d4"], depth=20)
        # loss = EP(0.0) - EP(-0.35) = 0.5000 - 0.4678 = 0.0322
        sf_after = StockfishResult(eval=-0.35, best_move="b8c6", pv=["b8c6"], depth=20)

        label, _ = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "GOOD")

    def test_label_inaccuracy(self) -> None:
        """Tests that a non-best move with 0.05 <= loss < 0.10 yields INACCURACY."""
        sf_before = StockfishResult(eval=0.0, best_move="d2d4", pv=["d2d4"], depth=20)
        # loss = EP(0.0) - EP(-0.80) = 0.5000 - 0.4269 = 0.0731
        sf_after = StockfishResult(eval=-0.80, best_move="b8c6", pv=["b8c6"], depth=20)

        label, _ = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "INACCURACY")

    def test_label_mistake(self) -> None:
        """Tests that a non-best move with 0.10 <= loss < 0.20 yields MISTAKE."""
        sf_before = StockfishResult(eval=0.0, best_move="d2d4", pv=["d2d4"], depth=20)
        # loss = EP(0.0) - EP(-1.60) = 0.5000 - 0.3568 = 0.1432
        sf_after = StockfishResult(eval=-1.60, best_move="b8c6", pv=["b8c6"], depth=20)

        label, _ = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "MISTAKE")

    def test_label_blunder(self) -> None:
        """Tests that a non-best move with loss >= 0.20 yields BLUNDER."""
        sf_before = StockfishResult(eval=0.0, best_move="d2d4", pv=["d2d4"], depth=20)
        # loss = EP(0.0) - EP(-3.50) = 0.5000 - 0.2160 = 0.2840 >= 0.20
        sf_after = StockfishResult(eval=-3.50, best_move="b8c6", pv=["b8c6"], depth=20)

        label, _ = classify_move(self.delta_white, [], sf_before, sf_after)
        self.assertEqual(label, "BLUNDER")

    def test_label_threshold_edges(self) -> None:
        """Tests exact threshold edges between EXCELLENT, GOOD, INACCURACY, MISTAKE, and BLUNDER."""
        sf_before = StockfishResult(eval=0.0, best_move="d2d4", pv=["d2d4"], depth=20)

        # 1. EXCELLENT vs GOOD edge (loss = 0.02)
        # loss = 0.019 -> EXCELLENT
        sf_exc = StockfishResult(eval=-0.2065, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_exc)[0], "EXCELLENT")
        # loss = 0.021 -> GOOD
        sf_good = StockfishResult(eval=-0.2283, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_good)[0], "GOOD")

        # 2. GOOD vs INACCURACY edge (loss = 0.05)
        # loss = 0.049 -> GOOD
        sf_good_edge = StockfishResult(eval=-0.5347, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_good_edge)[0], "GOOD")
        # loss = 0.051 -> INACCURACY
        sf_inacc = StockfishResult(eval=-0.5569, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_inacc)[0], "INACCURACY")

        # 3. INACCURACY vs MISTAKE edge (loss = 0.10)
        # loss = 0.099 -> INACCURACY
        sf_inacc_edge = StockfishResult(eval=-1.0912, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_inacc_edge)[0], "INACCURACY")
        # loss = 0.101 -> MISTAKE
        sf_mist = StockfishResult(eval=-1.1140, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_mist)[0], "MISTAKE")

        # 4. MISTAKE vs BLUNDER edge (loss = 0.20)
        # loss = 0.199 -> MISTAKE
        sf_mist_edge = StockfishResult(eval=-2.2885, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_mist_edge)[0], "MISTAKE")
        # loss = 0.201 -> BLUNDER
        sf_blund = StockfishResult(eval=-2.3143, best_move="", pv=[], depth=20)
        self.assertEqual(classify_move(self.delta_white, [], sf_before, sf_blund)[0], "BLUNDER")


class TestMissPostPass(unittest.TestCase):
    """Test suite for apply_miss_labels post-pass."""

    def test_apply_miss_labels_converts_inaccuracy_and_mistake(self) -> None:
        """Verifies that INACCURACY or MISTAKE becomes MISS after opponent loss >= 0.10 and EP(after) >= 0.45."""
        m0 = _make_dummy_move("e4", "white", "BEST", 0.0, 0.0, ep_loss=0.0)
        # Black blunders: ep_loss = 0.15 >= 0.10
        m1 = _make_dummy_move("e5", "black", "BLUNDER", 0.0, 2.0, ep_loss=0.15)
        # White plays an inaccuracy, but eval_after = +0.5 (White EP ~ 0.546 >= 0.45)
        m2 = _make_dummy_move("Nf3", "white", "INACCURACY", 2.0, 0.5, ep_loss=0.08)

        moves = [m0, m1, m2]
        apply_miss_labels(moves)

        self.assertEqual(moves[2].classification, "MISS")

    def test_apply_miss_labels_edge_opponent_loss(self) -> None:
        """Verifies opponent loss < 0.10 does NOT trigger MISS, but >= 0.10 does."""
        m0 = _make_dummy_move("e4", "white", "BEST", 0.0, 0.0, ep_loss=0.0)

        # Opponent loss = 0.099 (< 0.10)
        m1_small = _make_dummy_move("e5", "black", "INACCURACY", 0.0, 2.0, ep_loss=0.099)
        m2_stay = _make_dummy_move("Nf3", "white", "MISTAKE", 2.0, 0.0, ep_loss=0.08)
        moves_a = [m0, m1_small, m2_stay]
        apply_miss_labels(moves_a)
        self.assertEqual(moves_a[2].classification, "MISTAKE")

        # Opponent loss = 0.10 (>= 0.10)
        m1_edge = _make_dummy_move("e5", "black", "MISTAKE", 0.0, 2.0, ep_loss=0.10)
        m2_miss = _make_dummy_move("Nf3", "white", "MISTAKE", 2.0, 0.0, ep_loss=0.08)
        moves_b = [m0, m1_edge, m2_miss]
        apply_miss_labels(moves_b)
        self.assertEqual(moves_b[2].classification, "MISS")

    def test_apply_miss_labels_edge_ep_after(self) -> None:
        """A winning position retained is not a miss; giving it up is."""
        m0 = _make_dummy_move("e4", "white", "BEST", 0.0, 0.0, ep_loss=0.0)
        m1 = _make_dummy_move("e5", "black", "BLUNDER", 0.0, 2.0, ep_loss=0.25)

        # White eval_after = -2.0 (White EP ~ 0.324 < 0.45)
        m2_lost = _make_dummy_move("Nf3", "white", "MISTAKE", 2.0, 1.8, ep_loss=0.15)
        moves_a = [m0, m1, m2_lost]
        apply_miss_labels(moves_a)
        self.assertEqual(moves_a[2].classification, "MISTAKE")

        # White eval_after = 0.0 (White EP = 0.50 >= 0.45)
        m2_ok = _make_dummy_move("Nf3", "white", "MISTAKE", 2.0, 0.0, ep_loss=0.15)
        moves_b = [m0, m1, m2_ok]
        apply_miss_labels(moves_b)
        self.assertEqual(moves_b[2].classification, "MISS")

    def test_apply_miss_labels_does_not_affect_first_move_or_other_labels(self) -> None:
        """Verifies move 0 is never modified, and GOOD/BLUNDER moves remain unchanged."""
        m0 = _make_dummy_move("e4", "white", "INACCURACY", 0.0, -0.8, ep_loss=0.08)
        m1 = _make_dummy_move("e5", "black", "BLUNDER", -0.8, 2.0, ep_loss=0.25)
        m2_blunder = _make_dummy_move("Nf3", "white", "BLUNDER", 2.0, -2.0, ep_loss=0.35)
        m3_good = _make_dummy_move("Nc6", "black", "GOOD", -2.0, -1.8, ep_loss=0.03)

        moves = [m0, m1, m2_blunder, m3_good]
        apply_miss_labels(moves)

        self.assertEqual(moves[0].classification, "INACCURACY")
        self.assertEqual(moves[2].classification, "BLUNDER")
        self.assertEqual(moves[3].classification, "GOOD")

    def test_mate_allowed_miss(self) -> None:
        """Verifies that failing to keep an allowed forced mate (loss >= 0.10) is labeled MISS, but BLUNDER stays BLUNDER."""
        m0 = _make_dummy_move("e4", "white", "BEST", 0.0, 0.0, ep_loss=0.0)
        # Opponent allows forced mate for White: eval_after = 999.0
        m1 = _make_dummy_move("e5", "black", "BLUNDER", 0.0, 999.0, ep_loss=0.50)

        # White plays a non-mate move dropping advantage to +1.0 (ep_loss = 0.41 >= 0.10, initially MISTAKE)
        m2_mistake = _make_dummy_move("Nf3", "white", "MISTAKE", 999.0, 1.0, ep_loss=0.41)
        moves_a = [m0, m1, m2_mistake]
        apply_miss_labels(moves_a)
        self.assertEqual(moves_a[2].classification, "MISS")

        # White blunders (loss >= 0.20, classification BLUNDER): BLUNDER stays BLUNDER
        m2_blunder = _make_dummy_move("Nf3", "white", "BLUNDER", 999.0, -3.0, ep_loss=0.80)
        moves_b = [m0, m1, m2_blunder]
        apply_miss_labels(moves_b)
        self.assertEqual(moves_b[2].classification, "BLUNDER")


class TestCandidateSelector(unittest.TestCase):
    """Test suite for Stage 2 candidate selection rules."""

    def test_blunder_selected_as_candidate(self) -> None:
        """Verifies BLUNDER moves are selected for Stage 2 analysis."""
        from backend.inference.candidate_selector import is_candidate_for_deep_analysis

        delta_schema = PositionDeltaSchema(
            move_uci="d1h5", move_san="Qh5", color="white", piece_moved="queen", from_square="d1", to_square="h5"
        )
        move = MoveAnalysisSchema(
            move_san="Qh5",
            move_uci="d1h5",
            classification="BLUNDER",
            eval_before=0.8,
            eval_after=-3.5,
            eval_delta=-4.3,
            best_move="d4",
            best_move_explanation="",
            continuation=[],
            position_delta=delta_schema,
            concepts_matched=[],
            reasoning_chain=[],
            explanation="Blunder explanation",
            lesson="Lesson",
            explanation_source="template",
            player_level="intermediate",
        )
        self.assertTrue(is_candidate_for_deep_analysis(move))

    def test_quiet_good_move_not_selected_as_candidate(self) -> None:
        """Verifies quiet BEST/GOOD moves with minimal eval delta are not selected."""
        from backend.inference.candidate_selector import is_candidate_for_deep_analysis

        delta_schema = PositionDeltaSchema(
            move_uci="g1f3", move_san="Nf3", color="white", piece_moved="knight", from_square="g1", to_square="f3"
        )
        move = MoveAnalysisSchema(
            move_san="Nf3",
            move_uci="g1f3",
            classification="BEST",
            eval_before=0.3,
            eval_after=0.3,
            eval_delta=0.0,
            best_move="Nf3",
            best_move_explanation="",
            continuation=[],
            position_delta=delta_schema,
            concepts_matched=[],
            reasoning_chain=[],
            explanation="Best move explanation",
            lesson="Lesson",
            explanation_source="template",
            player_level="intermediate",
        )
        self.assertFalse(is_candidate_for_deep_analysis(move))


class TestBrilliantAndGreatRefinements(unittest.TestCase):
    """Specific tests verifying accurate classification of GREAT and BRILLIANT moves."""

    def test_englund_gambit_nc3_is_great_not_brilliant(self) -> None:
        """6. Nc3 in Englund Gambit is the only move maintaining advantage (GREAT, not BRILLIANT)."""
        fen = "r1b1kbnr/pppp1ppp/2n5/4P3/8/5N2/PqPBPPPP/RN1QKB1R w KQkq - 0 6"
        delta = compute_position_delta(fen, "b1c3")
        sf_before = StockfishResult(eval=+1.8, best_move="Nc3", pv=["b1c3", "f8b4"], depth=18, alt_evals=[-2.5])
        sf_after = StockfishResult(eval=+1.8, best_move="f8b4", pv=["f8b4", "a1b1"], depth=18)

        label, reason = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertEqual(label, "GREAT")
        self.assertIn("only move", reason)

    def test_englund_gambit_rb1_is_great_not_brilliant(self) -> None:
        """7. Rb1 in Englund Gambit is the only move maintaining advantage (GREAT, not BRILLIANT)."""
        fen = "r1b1k1nr/pppp1ppp/2n5/4P3/1b6/2N2N2/PqPBPPPP/R2QKB1R w KQkq - 2 7"
        delta = compute_position_delta(fen, "a1b1")
        sf_before = StockfishResult(eval=+2.0, best_move="Rb1", pv=["a1b1", "b2a3"], depth=18, alt_evals=[-2.8])
        sf_after = StockfishResult(eval=+2.0, best_move="b2a3", pv=["b2a3", "b1b3"], depth=18)

        label, reason = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertEqual(label, "GREAT")
        self.assertIn("only move", reason)

    def test_opera_game_qb8_is_brilliant(self) -> None:
        """16. Qb8+ in Morphy's Opera Game is a sound queen sacrifice (BRILLIANT)."""
        fen = "4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16"
        delta = compute_position_delta(fen, "b3b8")
        sf_before = StockfishResult(eval=+5.0, best_move="Qb8+", pv=["b3b8", "d7b8", "d1d8"], depth=18)
        sf_after = StockfishResult(eval=+5.0, best_move="d7b8", pv=["d7b8", "d1d8"], depth=18)

        label, reason = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertEqual(label, "BRILLIANT")
        self.assertIn("piece sacrifice", reason)

    def test_greek_gift_bxh7_is_brilliant(self) -> None:
        """Bxh7+ Greek gift sacrifice is a sound bishop sacrifice (BRILLIANT)."""
        fen = "r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2NBPN2/PP3PPP/R1BQK2R w KQ - 0 8"
        delta = compute_position_delta(fen, "d3h7")
        sf_before = StockfishResult(eval=+1.5, best_move="Bxh7+", pv=["d3h7", "g8h7", "f3g5"], depth=18)
        sf_after = StockfishResult(eval=+1.5, best_move="g8h7", pv=["g8h7", "f3g5"], depth=18)

        label, reason = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertEqual(label, "BRILLIANT")
        self.assertIn("piece sacrifice", reason)

    def test_defended_piece_attacked_by_equal_piece_not_brilliant(self) -> None:
        """A defended piece attacked by equal value (e.g. Bishop attacks Knight) is an equal trade, never BRILLIANT."""
        fen = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen, "g1f3")
        # Pretend delta indicates moved piece attacked by bishop of value 3, but defender count is 1
        delta.moved_piece_attacked = True
        delta.moved_piece_attacker_value = 3
        delta.moved_piece_defender_count_after = 1

        sf_before = StockfishResult(eval=+0.3, best_move="Nf3", pv=["g1f3"], depth=18, alt_evals=[+0.25])
        sf_after = StockfishResult(eval=+0.3, best_move="b8c6", pv=["b8c6"], depth=18)

        label, _ = classify_move(delta, [], sf_before, sf_after, fen_before=fen)
        self.assertNotEqual(label, "BRILLIANT")
        self.assertEqual(label, "BEST")

    def test_pinned_pawn_cannot_accept_bishop_sacrifice(self) -> None:
        board = chess.Board("4k3/4p3/8/8/3B4/8/8/K3R3 w - - 0 1")
        move = chess.Move.from_uci("d4f6")
        delta = compute_position_delta(board.fen(), move.uci())
        after = board.copy()
        after.push(move)
        self.assertIn(chess.E7, after.attackers(chess.BLACK, chess.F6))
        self.assertNotIn(chess.Move.from_uci("e7f6"), after.legal_moves)
        self.assertFalse(is_minor_or_major_sacrifice(delta, board.fen(), ["e8d7"]))
        before = StockfishResult(0.3, move.uci(), [move.uci()], 20)
        reply = StockfishResult(0.3, "e8d7", ["e8d7"], 20)
        self.assertEqual(classify_move(delta, [], before, reply, fen_before=board.fen())[0], "BEST")

    def test_scandinavian_queen_capture_is_not_a_sacrifice(self) -> None:
        board = chess.Board()
        for san in ("e4", "d5", "exd5", "Qxd5", "d4", "Nc6", "Nf3", "Bg4", "c4", "Bxf3"):
            board.push_san(san)
        move = board.parse_san("cxd5")
        delta = compute_position_delta(board.fen(), move.uci())
        after = board.copy()
        after.push(move)
        reply = after.parse_san("Bxd1")
        self.assertEqual(board.piece_at(move.to_square).piece_type, chess.QUEEN)
        self.assertEqual(after.piece_at(reply.to_square).piece_type, chess.QUEEN)
        self.assertFalse(is_minor_or_major_sacrifice(delta, board.fen(), [reply.uci(), "e1d1"]))
        before = StockfishResult(0.5, move.uci(), [move.uci(), reply.uci()], 20)
        after_eval = StockfishResult(0.5, reply.uci(), [reply.uci(), "e1d1"], 20)
        self.assertEqual(classify_move(delta, [], before, after_eval, fen_before=board.fen())[0], "BEST")

    def test_equal_exchange_is_not_a_sacrifice(self) -> None:
        board = chess.Board("4k3/8/4b3/8/2P5/2N5/8/4K3 w - - 0 1")
        delta = compute_position_delta(board.fen(), "c3d5")
        self.assertFalse(is_minor_or_major_sacrifice(delta, board.fen(), ["e6d5", "c4d5"]))

    def test_newly_exposed_other_piece_can_be_sacrificed(self) -> None:
        board = chess.Board("4k3/8/8/q7/8/2N5/1B6/4K3 w - - 0 1")
        delta = compute_position_delta(board.fen(), "b2a3")
        self.assertTrue(is_minor_or_major_sacrifice(delta, board.fen(), ["a5c3"]))

    def test_discovered_check_can_offer_an_already_attacked_rook(self) -> None:
        board = chess.Board("r1bqk2r/pp1p1ppp/8/4N3/1b6/8/PPP2PPP/RNBQR1K1 w kq - 0 1")
        delta = compute_position_delta(board.fen(), "e5c6")
        after = board.copy()
        after.push_uci("e5c6")
        self.assertIn(chess.E1, after.checkers())
        self.assertIn(chess.Move.from_uci("b4e1"), after.legal_moves)
        self.assertTrue(is_minor_or_major_sacrifice(delta, board.fen()))

    def test_essential_rook_sacrifice_in_winning_mate_is_brilliant(self) -> None:
        board = chess.Board()
        for san in ("e4", "e5", "Nf3", "d6", "d4", "Bg4", "dxe5", "Bxf3", "Qxf3", "dxe5",
                    "Bc4", "Nf6", "Qb3", "Qe7", "Nc3", "c6", "Bg5", "b5", "Nxb5", "cxb5",
                    "Bxb5+", "Nbd7", "O-O-O", "Rd8"):
            board.push_san(san)
        root = board.fen()
        continuation = [board.push_san(san).uci() for san in
                        ("Rxd7", "Rxd7", "Rd1", "Qe6", "Bxd7+", "Nxd7", "Qb8+", "Nxb8", "Rd8#")]
        self.assertTrue(board.is_checkmate())
        delta = compute_position_delta(root, continuation[0])
        self.assertTrue(is_minor_or_major_sacrifice(delta, root, continuation[1:]))
        before = StockfishResult(994.0, continuation[0], continuation, 22, mate_in=5, alt_evals=[0.4])
        after = StockfishResult(995.0, continuation[1], continuation[1:], 22, mate_in=4)
        self.assertEqual(classify_move(delta, [], before, after, fen_before=root)[0], "BRILLIANT")
        # Another overwhelmingly winning move removes the need for this sacrifice.
        before.alt_evals = [8.5]
        self.assertEqual(classify_move(delta, [], before, after, fen_before=root)[0], "BEST")
        # A score still saturated near a win cannot hide the loss of forced mate.
        before.alt_evals = [0.4]
        after.eval = 50.0
        after.mate_in = None
        self.assertNotEqual(classify_move(delta, [], before, after, fen_before=root)[0], "BRILLIANT")


if __name__ == "__main__":
    unittest.main()
