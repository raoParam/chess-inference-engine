"""Unit tests for the LLM Explanation Generator.

Layer: Testing
Responsibility: Validates that llm_generator.py handles API responses, splits explanations
and lessons, and fails gracefully with None on exceptions or invalid credentials.
"""

import io
import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch
import urllib.error

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.engine.position_delta import compute_position_delta
from backend.explanation.llm_generator import generate_with_llm
from backend.inference.concept_matcher import match_concepts
from backend.models import ConceptMatch, PositionDelta, StockfishResult


class TestLLMGenerator(unittest.TestCase):
    """Test suite for LLM Generator layer."""

    def setUp(self) -> None:
        fen_before = "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
        self.delta = compute_position_delta(fen_before, "d1h5")
        self.sf_before = StockfishResult(eval=+0.8, best_move="d2d4", pv=["d2d4"], depth=20)
        self.sf_after = StockfishResult(eval=-3.5, best_move="f6h5", pv=["f6h5"], depth=20)
        self.concepts = match_concepts(self.delta, self.sf_after)

    @patch("urllib.request.urlopen")
    def test_mock_successful_api_call(self, mock_urlopen: MagicMock) -> None:
        """Tests successful LLM response parsing into explanation and lesson."""
        mock_response_text = json.dumps({
            "content": [
                {
                    "text": "Your queen moved to h5 where it was immediately attacked by the knight on f6 with no defenders. This lost your queen for nothing.\nLesson: Always verify that your piece has protection before placing it on an aggressive square."
                }
            ]
        }).encode("utf-8")

        mock_context = MagicMock()
        mock_context.read.return_value = mock_response_text
        mock_context.__enter__.return_value = mock_context
        mock_urlopen.return_value = mock_context

        result = generate_with_llm(
            delta=self.delta,
            concepts=self.concepts,
            stockfish_before=self.sf_before,
            stockfish_after=self.sf_after,
            classification="BLUNDER",
            player_level="intermediate",
            api_key="mock_api_key_12345",
        )

        self.assertIsNotNone(result)
        explanation, lesson = result  # type: ignore
        self.assertIn("queen moved to h5", explanation)
        self.assertIn("Always verify that your piece has protection", lesson)

    @patch("urllib.request.urlopen")
    def test_mock_api_call_missing_lesson(self, mock_urlopen: MagicMock) -> None:
        """Tests that response without 'Lesson:' returns full text as explanation and empty lesson."""
        mock_response_text = json.dumps({
            "content": [
                {
                    "text": "Your queen moved to h5 where it can be captured by the knight on f6."
                }
            ]
        }).encode("utf-8")

        mock_context = MagicMock()
        mock_context.read.return_value = mock_response_text
        mock_context.__enter__.return_value = mock_context
        mock_urlopen.return_value = mock_context

        result = generate_with_llm(
            delta=self.delta,
            concepts=self.concepts,
            stockfish_before=self.sf_before,
            stockfish_after=self.sf_after,
            classification="BLUNDER",
            player_level="beginner",
            api_key="mock_api_key_12345",
        )

        self.assertIsNotNone(result)
        explanation, lesson = result  # type: ignore
        self.assertIn("Your queen moved to h5", explanation)
        self.assertEqual(lesson, "")

    @patch("urllib.request.urlopen")
    def test_api_exception_returns_none_silently(self, mock_urlopen: MagicMock) -> None:
        """Tests that any network or HTTP exception returns None without raising."""
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        result = generate_with_llm(
            delta=self.delta,
            concepts=self.concepts,
            stockfish_before=self.sf_before,
            stockfish_after=self.sf_after,
            classification="BLUNDER",
            player_level="intermediate",
            api_key="mock_api_key_12345",
        )

        self.assertIsNone(result)

    def test_empty_api_key_returns_none(self) -> None:
        """Tests that an empty API key immediately returns None without calling network."""
        result = generate_with_llm(
            delta=self.delta,
            concepts=self.concepts,
            stockfish_before=self.sf_before,
            stockfish_after=self.sf_after,
            classification="BLUNDER",
            player_level="intermediate",
            api_key="",
        )

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
