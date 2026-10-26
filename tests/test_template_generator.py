"""Unit tests for the Deterministic Template Generator.

Layer: Testing
Responsibility: Validates that template_generator.py correctly fills JSON templates,
handles missing variables gracefully with '?', and provides appropriate lessons across player levels.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.engine.position_delta import compute_position_delta
from backend.explanation.template_generator import (
    FALLBACK_LESSON,
    format_eval_delta,
    generate_explanation,
    load_templates,
)
from backend.inference.concept_matcher import match_concepts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


class TestTemplateGenerator(unittest.TestCase):
    """Test suite for Template Generator layer."""

    def test_format_eval_delta(self) -> None:
        """Tests eval delta string formatting."""
        self.assertEqual(format_eval_delta(+4.3), "improved by 4.3 pawns")
        self.assertEqual(format_eval_delta(-4.3), "dropped by 4.3 pawns")
        self.assertEqual(format_eval_delta(0.0), "unchanged")
        self.assertEqual(format_eval_delta(0.02), "unchanged")

    def test_qh5_beginner_template_filling(self) -> None:
        """Tests Qh5 scenario fills piece and square without '?' placeholders."""
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        delta = compute_position_delta(fen_before, "d1h5")
        sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=20)
        sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=20)

        concepts = match_concepts(delta, sf_after)
        explanation, lesson = generate_explanation(
            concepts=concepts,
            delta=delta,
            stockfish=sf_after,
            player_level="beginner",
            classification="BLUNDER",
            eval_delta=-4.3,
            stockfish_before=sf_before,
        )

        self.assertIn("queen", explanation.lower())
        self.assertIn("h5", explanation)
        self.assertNotIn("?", explanation)
        self.assertTrue(len(lesson) > 0)

    def test_unknown_concept_uses_fallback(self) -> None:
        """Tests that an unknown concept ID gracefully uses fallback template without crashing."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "f1c4")
        sf_after = StockfishResult(eval=+0.3, best_move="f1c4", pv=["f1c4"], depth=20)
        sf_before = StockfishResult(eval=+0.3, best_move="f1c4", pv=["f1c4"], depth=20)

        unknown_concept = ConceptMatch(
            concept_id="unknown_mythical_concept",
            confidence="high",
            evidence=[],
        )

        explanation, lesson = generate_explanation(
            concepts=[unknown_concept],
            delta=delta,
            stockfish=sf_after,
            player_level="intermediate",
            classification="GOOD",
            eval_delta=0.0,
            stockfish_before=sf_before,
        )

        self.assertTrue(len(explanation) > 0)
        self.assertEqual(lesson, FALLBACK_LESSON)

    def test_empty_concepts_uses_fallback(self) -> None:
        """Tests that empty concepts list uses fallback template."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "a2a3")
        sf_after = StockfishResult(eval=+0.1, best_move="Nf3", pv=["Nf3"], depth=20)

        explanation, lesson = generate_explanation(
            concepts=[],
            delta=delta,
            stockfish=sf_after,
            player_level="advanced",
            classification="GOOD",
            eval_delta=0.0,
        )

        self.assertIn("Evaluation shifted", explanation)
        self.assertEqual(lesson, FALLBACK_LESSON)

    def test_black_move_eval_delta_perspective(self) -> None:
        """Tests that Black's move uses mover-perspective eval_delta for explanation formatting."""
        fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
        delta = compute_position_delta(fen_before, "a2a3")
        sf_after = StockfishResult(eval=+1.5, best_move="Nf3", pv=["Nf3"], depth=20)

        # For Black with eval_delta = -1.2 (dropped by 1.2 pawns from Black's view)
        explanation, _ = generate_explanation(
            concepts=[],
            delta=delta,
            stockfish=sf_after,
            player_level="advanced",
            classification="GOOD",
            eval_delta=-1.2,
        )

        self.assertIn("dropped by 1.2 pawns", explanation)


if __name__ == "__main__":
    unittest.main()
