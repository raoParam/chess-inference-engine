"""Automated test suite verifying the Chess Accuracy Benchmark (Phase F).

Ensures that:
1. All 50 curated benchmark positions evaluate deterministically.
2. Classification accuracy meets or exceeds 95%.
3. Concept recall meets or exceeds 85%.
4. Refutation correctness meets or exceeds 95%.
5. Explanation grounding meets or exceeds 95%.
6. False Brilliant and False Great guards never regress.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from benchmark.dataset import get_curated_benchmark_positions
from benchmark.evaluator import evaluate_suite


class TestAccuracyBenchmark(unittest.TestCase):
    """Test suite running the full Phase F accuracy benchmark and asserting regression thresholds."""

    @classmethod
    def setUpClass(cls):
        cls.positions = get_curated_benchmark_positions()
        cls.summary, cls.results = evaluate_suite(cls.positions)

    def test_benchmark_dataset_integrity(self) -> None:
        """Verifies benchmark dataset contains 50 diverse, valid chess positions."""
        self.assertEqual(len(self.positions), 50, "Expected exactly 50 curated benchmark positions")
        categories = {p.category for p in self.positions}
        expected_categories = {
            "tactical_fork",
            "tactical_pin",
            "tactical_skewer",
            "tactical_discovered_attack",
            "tactical_sacrifice",
            "tactical_mating_threat",
            "positional_passed_pawn",
            "positional_isolated_pawn",
            "positional_king_safety",
            "positional_development",
            "positional_piece_activity",
            "classification_best",
            "classification_great",
            "classification_brilliant",
            "classification_good",
            "classification_inaccuracy",
            "classification_mistake",
            "classification_blunder",
            "classification_miss",
            "refutation_correct_punishment",
            "refutation_unsound_tactical_attempt",
            "edge_forced_move",
            "edge_equal_eval",
            "edge_mate_sequence",
            "edge_insufficient_evidence",
        }
        for cat in expected_categories:
            self.assertIn(cat, categories, f"Missing required benchmark category: {cat}")

    def test_classification_accuracy_threshold(self) -> None:
        """Verifies move classification accuracy meets standard (>= 95%)."""
        self.assertGreaterEqual(
            self.summary.classification_accuracy,
            95.0,
            f"Classification accuracy ({self.summary.classification_accuracy}%) fell below 95% threshold.",
        )

    def test_concept_recall_threshold(self) -> None:
        """Verifies tactical and positional concept recall meets standard (>= 85%)."""
        self.assertGreaterEqual(
            self.summary.concept_macro_recall,
            85.0,
            f"Concept macro recall ({self.summary.concept_macro_recall}%) fell below 85% threshold.",
        )

    def test_refutation_correctness_threshold(self) -> None:
        """Verifies tactical refutation correctness meets standard (>= 95%)."""
        self.assertGreaterEqual(
            self.summary.refutation_correctness_rate,
            95.0,
            f"Refutation correctness rate ({self.summary.refutation_correctness_rate}%) fell below 95% threshold.",
        )

    def test_explanation_grounding_threshold(self) -> None:
        """Verifies factual grounding rate meets standard (>= 95%)."""
        self.assertGreaterEqual(
            self.summary.explanation_grounding_rate,
            95.0,
            f"Explanation grounding rate ({self.summary.explanation_grounding_rate}%) fell below 95% threshold.",
        )

    def test_zero_false_brilliant_and_false_great(self) -> None:
        """Verifies zero false brilliant classifications and zero false great moves."""
        self.assertEqual(
            self.summary.false_brilliant_count,
            0,
            f"Detected {self.summary.false_brilliant_count} false brilliant classification(s).",
        )
        self.assertEqual(
            self.summary.false_great_count,
            0,
            f"Detected {self.summary.false_great_count} false great classification(s).",
        )

    def test_overall_benchmark_pass_rate(self) -> None:
        """Verifies overall test pass rate meets high reliability standard (>= 90%)."""
        pass_rate = (self.summary.passed_all / self.summary.total_positions) * 100.0
        self.assertGreaterEqual(
            pass_rate,
            90.0,
            f"Overall benchmark pass rate ({pass_rate}%) fell below 90% threshold.",
        )


if __name__ == "__main__":
    unittest.main()
