"""Unit tests for the Player Level Adapter and Game Summary.

Layer: Testing
Responsibility: Validates that level_adapter.py properly converts Elo ratings to coaching tiers,
simplifies technical chess jargon for beginners, and preserves terminology for intermediate/advanced players.
"""

import os
import sys
import unittest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.explanation.level_adapter import adapt_lesson, estimate_level_from_elo


class TestLevelAdapter(unittest.TestCase):
    """Test suite for Level Adapter."""

    def test_estimate_level_from_elo(self) -> None:
        """Tests Elo rating to player tier mapping."""
        self.assertEqual(estimate_level_from_elo(600), "beginner")
        self.assertEqual(estimate_level_from_elo(999), "beginner")
        self.assertEqual(estimate_level_from_elo(1200), "intermediate")
        self.assertEqual(estimate_level_from_elo(1599), "intermediate")
        self.assertEqual(estimate_level_from_elo(1800), "advanced")
        self.assertEqual(estimate_level_from_elo(2400), "advanced")

    def test_adapt_lesson_beginner_simplification(self) -> None:
        """Tests that chess jargon is simplified for beginners."""
        lesson_with_jargon = "Develop with tempo to create an outpost for your knight."
        adapted = adapt_lesson(lesson_with_jargon, "beginner")
        self.assertNotIn("tempo", adapted)
        self.assertNotIn("outpost", adapted)
        self.assertIn("time and initiative", adapted)
        self.assertIn("strong secure square", adapted)

    def test_adapt_lesson_intermediate_advanced_preserved(self) -> None:
        """Tests that chess terminology is preserved for intermediate and advanced tiers."""
        lesson_with_jargon = "Develop with tempo to secure your central outpost."
        intermediate_adapted = adapt_lesson(lesson_with_jargon, "intermediate")
        advanced_adapted = adapt_lesson(lesson_with_jargon, "advanced")

        self.assertIn("tempo", intermediate_adapted)
        self.assertIn("tempo", advanced_adapted)


if __name__ == "__main__":
    unittest.main()
