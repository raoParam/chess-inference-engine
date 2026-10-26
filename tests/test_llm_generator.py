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

from backend.explanation.llm_generator import (
    call_anthropic,
    call_gemini,
    get_explanation,
)


class TestLLMGenerator(unittest.TestCase):
    """Test suite for LLM Generator layer."""

    @patch("urllib.request.urlopen")
    def test_call_gemini_success(self, mock_urlopen: MagicMock) -> None:
        """Tests that call_gemini correctly parses a valid Gemini API response."""
        expected_text = "Your knight move creates a fork attacking both the king and queen."
        mock_response_text = json.dumps({
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": expected_text
                            }
                        ]
                    }
                }
            ]
        }).encode("utf-8")

        mock_context = MagicMock()
        mock_context.read.return_value = mock_response_text
        mock_context.__enter__.return_value = mock_context
        mock_urlopen.return_value = mock_context

        result = call_gemini(
            prompt="Analyze move Nc7",
            api_key="mock_gemini_api_key",
        )

        self.assertIsNotNone(result)
        self.assertEqual(result, expected_text)

    @patch("urllib.request.urlopen")
    def test_call_gemini_failure_returns_none(self, mock_urlopen: MagicMock) -> None:
        """Tests that network/API exceptions in call_gemini return None silently."""
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://generativelanguage.googleapis.com",
            code=429,
            msg="Rate limit exceeded",
            hdrs=MagicMock(),
            fp=None,
        )

        result = call_gemini(
            prompt="Analyze move Nc7",
            api_key="mock_gemini_api_key",
        )

        self.assertIsNone(result)

    def test_call_gemini_empty_inputs_returns_none(self) -> None:
        """Tests that empty prompt or empty api_key immediately returns None."""
        self.assertIsNone(call_gemini("", "mock_key"))
        self.assertIsNone(call_gemini("prompt", ""))

    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.call_anthropic")
    def test_get_explanation_user_key_gemini(
        self, mock_anthropic: MagicMock, mock_gemini: MagicMock
    ) -> None:
        """Tests that user_api_key with user_provider='gemini' routes to call_gemini."""
        mock_gemini.return_value = "Gemini response"
        result = get_explanation(
            prompt="Analyze move",
            user_api_key="user_gemini_key",
            user_provider="gemini",
        )
        self.assertEqual(result, "Gemini response")
        mock_gemini.assert_called_once_with("Analyze move", "user_gemini_key")
        mock_anthropic.assert_not_called()

    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.call_anthropic")
    def test_get_explanation_user_key_anthropic_default(
        self, mock_anthropic: MagicMock, mock_gemini: MagicMock
    ) -> None:
        """Tests that user_api_key with default provider routes to call_anthropic."""
        mock_anthropic.return_value = "Anthropic response"
        result = get_explanation(
            prompt="Analyze move",
            user_api_key="user_anthropic_key",
            user_provider=None,
        )
        self.assertEqual(result, "Anthropic response")
        mock_anthropic.assert_called_once_with("Analyze move", "user_anthropic_key")
        mock_gemini.assert_not_called()

    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_1", "env_gemini_key_1")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_2", "env_gemini_key_2")
    def test_get_explanation_fallback_to_gemini_key_1(self, mock_gemini: MagicMock) -> None:
        """Tests fallback to GEMINI_API_KEY_1 when no user key is provided."""
        mock_gemini.return_value = "Gemini key 1 response"
        result = get_explanation(prompt="Analyze move")
        self.assertEqual(result, "Gemini key 1 response")
        mock_gemini.assert_called_once_with("Analyze move", "env_gemini_key_1")

    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_1", "env_gemini_key_1")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_2", "env_gemini_key_2")
    def test_get_explanation_fallback_to_gemini_key_2_when_key_1_fails(
        self, mock_gemini: MagicMock
    ) -> None:
        """Tests fallback to GEMINI_API_KEY_2 when GEMINI_API_KEY_1 returns None."""
        mock_gemini.side_effect = [None, "Gemini key 2 response"]
        result = get_explanation(prompt="Analyze move")
        self.assertEqual(result, "Gemini key 2 response")
        self.assertEqual(mock_gemini.call_count, 2)

    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_1", "")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_2", "")
    def test_get_explanation_all_fail_returns_none(self, mock_gemini: MagicMock) -> None:
        """Tests that get_explanation returns None when no keys are available."""
        result = get_explanation(prompt="Analyze move")
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()


