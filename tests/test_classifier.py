"""Unit tests for the Move Classifier.

Layer: Testing
Responsibility: Validates that classifier.py correctly classifies moves into BLUNDER,
MISTAKE, INACCURACY, GOOD, and BEST based on eval deltas, best move matching, and tactical signals.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.engine.position_delta import compute_position_delta
from backend.inference.classifier import classify_move, get_best_move_explanation
from backend.inference.concept_matcher import match_concepts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


class TestClassifier(unittest.TestCase):
    """Test suite for Move Classifier."""

    def test_classify_qh5_blunder(self) -> None:
        """Tests that Qh5 with -4.3 eval delta is classified as BLUNDER."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=20)
        sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, reason = classify_move(delta, concepts, sf_before, sf_after)

        self.assertEqual(label, "BLUNDER")
        self.assertIn("4.3", reason)

    def test_classify_best_move_match(self) -> None:
        """Tests that matching the engine's best move yields BEST."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "g1f3")
        sf_before = StockfishResult(eval=+0.3, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=+0.3, best_move="b8c6", pv=["b8c6"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, reason = classify_move(delta, concepts, sf_before, sf_after)

        self.assertEqual(label, "BEST")

    def test_classify_mistake(self) -> None:
        """Tests that an eval drop of -1.2 yields MISTAKE."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "a2a3")
        sf_before = StockfishResult(eval=+0.4, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=-0.8, best_move="d7d5", pv=["d7d5"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, _ = classify_move(delta, concepts, sf_before, sf_after)

        self.assertEqual(label, "MISTAKE")

    def test_classify_inaccuracy(self) -> None:
        """Tests that an eval drop of -0.5 yields INACCURACY."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "h2h3")
        sf_before = StockfishResult(eval=+0.3, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=-0.2, best_move="g8f6", pv=["g8f6"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, _ = classify_move(delta, concepts, sf_before, sf_after)

        self.assertEqual(label, "INACCURACY")

    def test_classify_good_move(self) -> None:
        """Tests that an eval drop of -0.1 yields GOOD."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "b1c3")
        sf_before = StockfishResult(eval=+0.3, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=+0.2, best_move="g8f6", pv=["g8f6"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, _ = classify_move(delta, concepts, sf_before, sf_after)

        self.assertEqual(label, "GOOD")

    def test_classify_sacrifice_with_positive_eval_not_blunder(self) -> None:
        """Tests that a tactical sacrifice where material is lost but eval remains positive is not a BLUNDER."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        # Simulate material down by modifying delta.material_delta
        delta.material_delta = -300
        sf_before = StockfishResult(eval=+2.0, best_move="d1h5", pv=["d1h5"], depth=20)
        sf_after = StockfishResult(eval=+1.8, best_move="f6h5", pv=["f6h5"], depth=20)

        concepts = match_concepts(delta, sf_after)
        label, _ = classify_move(delta, concepts, sf_before, sf_after)

        self.assertNotEqual(label, "BLUNDER")

    def test_classify_great_move(self) -> None:
        """Tests that a move creating a fork with high eval gain is classified as GREAT."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "g1f3")
        delta.material_delta = 0
        sf_before = StockfishResult(eval=+0.2, best_move="Nf3", pv=["Nf3"], depth=20)
        sf_after = StockfishResult(eval=+1.0, best_move="b8c6", pv=["b8c6"], depth=20)

        fork_concept = ConceptMatch(concept_id="fork", confidence="high", evidence=[])
        label, reason = classify_move(delta, [fork_concept], sf_before, sf_after)
        self.assertEqual(label, "GREAT")
        self.assertIn("Sharp tactical or strategic find", reason)

    def test_classify_brilliant_move(self) -> None:
        """Tests that a genuine piece sacrifice leading to winning advantage is classified as BRILLIANT."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        delta.material_delta = -300  # sacrificed bishop/knight
        sf_before = StockfishResult(eval=+0.5, best_move="d1h5", pv=["d1h5"], depth=20)
        sf_after = StockfishResult(eval=+2.5, best_move="f6h5", pv=["f6h5"], depth=20)

        label, reason = classify_move(delta, [], sf_before, sf_after)
        self.assertEqual(label, "BRILLIANT")
        self.assertIn("Extraordinary piece sacrifice", reason)

        fork_concept = ConceptMatch(
            concept_id="fork",
            confidence="high",
            evidence=["forks_created > 0"],
        )
        reason = get_best_move_explanation("Nd5", [fork_concept])
        self.assertIn("fork", reason)


class TestCandidateSelector(unittest.TestCase):
    """Test suite for Stage 2 candidate selection rules."""

    def test_blunder_selected_as_candidate(self) -> None:
        """Verifies BLUNDER moves are selected for Stage 2 analysis."""
        from backend.inference.candidate_selector import is_candidate_for_deep_analysis
        from backend.models import MoveAnalysisSchema, PositionDeltaSchema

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
        from backend.models import MoveAnalysisSchema, PositionDeltaSchema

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


if __name__ == "__main__":
    unittest.main()
