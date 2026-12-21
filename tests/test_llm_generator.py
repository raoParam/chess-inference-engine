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
    _GROQ_COOLDOWN_UNTIL,
    _KEY_COOLDOWN_UNTIL,
    _eval_phrase,
    build_llm_prompt,
    call_anthropic,
    call_gemini,
    call_groq,
    get_explanation,
)
from backend.config import MATE_EVAL_MAX
from backend.models import ConceptMatch, StockfishResult
from backend.engine.position_delta import compute_position_delta


class TestLLMGenerator(unittest.TestCase):
    """Test suite for LLM Generator layer."""

    def setUp(self) -> None:
        _KEY_COOLDOWN_UNTIL.clear()
        _GROQ_COOLDOWN_UNTIL.clear()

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

    @patch("urllib.request.urlopen")
    def test_call_gemini_cooldown_after_429_per_day(self, mock_urlopen: MagicMock) -> None:
        """Tests that a 429 response containing 'per day' sets cooldown and blocks second call."""
        error_body = b'{"error": {"code": 429, "message": "Resource has been exhausted (check quota per day)."}}'
        mock_fp = io.BytesIO(error_body)
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://generativelanguage.googleapis.com",
            code=429,
            msg="Quota exceeded",
            hdrs=MagicMock(),
            fp=mock_fp,
        )

        test_key = "test_cooldown_key_429"
        first_result = call_gemini("Prompt 1", test_key)
        self.assertIsNone(first_result)
        self.assertEqual(mock_urlopen.call_count, 1)

        mock_urlopen.reset_mock()
        second_result = call_gemini("Prompt 2", test_key)
        self.assertIsNone(second_result)
        mock_urlopen.assert_not_called()

    @patch("urllib.request.urlopen")
    def test_call_groq_success(self, mock_urlopen: MagicMock) -> None:
        """Tests that call_groq correctly parses a valid Groq API response."""
        mock_response_text = json.dumps({
            "choices": [
                {
                    "message": {
                        "content": "hi"
                    }
                }
            ]
        }).encode("utf-8")

        mock_context = MagicMock()
        mock_context.read.return_value = mock_response_text
        mock_context.__enter__.return_value = mock_context
        mock_urlopen.return_value = mock_context

        result = call_groq(
            prompt="Analyze move",
            api_key="mock_groq_api_key",
            model="openai/gpt-oss-120b",
        )

        self.assertEqual(result, "hi")

    @patch("urllib.request.urlopen")
    def test_call_groq_cooldown_after_429(self, mock_urlopen: MagicMock) -> None:
        """Tests that a 429 response with retry-after header sets cooldown and blocks second call."""
        error_body = b'{"error": {"message": "Rate limit reached"}}'
        mock_fp = io.BytesIO(error_body)
        mock_headers = MagicMock()
        mock_headers.get.side_effect = lambda k, default=None: "3600" if k.lower() == "retry-after" else default

        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://api.groq.com/openai/v1/chat/completions",
            code=429,
            msg="Too Many Requests",
            hdrs=mock_headers,
            fp=mock_fp,
        )

        model = "openai/gpt-oss-120b"
        key = "mock_groq_api_key"

        first_result = call_groq("Prompt 1", key, model)
        self.assertIsNone(first_result)
        self.assertEqual(mock_urlopen.call_count, 1)

        mock_urlopen.reset_mock()
        second_result = call_groq("Prompt 2", key, model)
        self.assertIsNone(second_result)
        mock_urlopen.assert_not_called()

    def test_call_gemini_empty_inputs_returns_none(self) -> None:
        """Tests that empty prompt or empty api_key immediately returns None."""
        self.assertIsNone(call_gemini("", "mock_key"))
        self.assertIsNone(call_gemini("prompt", ""))

    @patch("backend.explanation.llm_generator.time.sleep")
    @patch("urllib.request.urlopen")
    def test_groq_json_mode_retries_503_once(self, mock_urlopen, mock_sleep):
        mock_response = MagicMock()
        mock_response.__enter__.return_value = mock_response
        mock_response.read.return_value = b'{"choices":[{"message":{"content":"{}"}}]}'
        mock_urlopen.side_effect = [urllib.error.HTTPError("https://api.groq.com", 503, "", {}, None), mock_response]
        prompt = "Return only a JSON object with string fields headline"
        self.assertEqual(call_groq(prompt, "test-key", "openai/gpt-oss-120b"), "{}")
        self.assertEqual(mock_urlopen.call_count, 2)
        self.assertEqual(json.loads(mock_urlopen.call_args.args[0].data)["response_format"], {"type": "json_object"})
        mock_sleep.assert_called_once_with(1)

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

    @patch("backend.explanation.llm_generator.call_groq")
    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.call_anthropic")
    def test_get_explanation_user_key_groq(
        self, mock_anthropic: MagicMock, mock_gemini: MagicMock, mock_groq: MagicMock
    ) -> None:
        """Tests that user_api_key with user_provider='groq' routes to call_groq."""
        mock_groq.return_value = "Groq response"
        result = get_explanation(
            prompt="Analyze move",
            user_api_key="user_groq_key",
            user_provider="groq",
        )
        self.assertEqual(result, "Groq response")
        mock_groq.assert_called_once_with("Analyze move", "user_groq_key", "openai/gpt-oss-120b")
        mock_gemini.assert_not_called()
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
    @patch("backend.explanation.llm_generator.call_groq")
    @patch("backend.explanation.llm_generator.GROQ_API_KEY", "server_groq_key")
    def test_get_explanation_server_groq_fallback(
        self, mock_groq: MagicMock, mock_gemini: MagicMock
    ) -> None:
        """Tests that server GROQ_API_KEY is used before Gemini."""
        mock_groq.return_value = "Server Groq response"
        result = get_explanation(prompt="Analyze move")
        self.assertEqual(result, "Server Groq response")
        mock_groq.assert_called_once_with("Analyze move", "server_groq_key", "openai/gpt-oss-120b")
        mock_gemini.assert_not_called()

    @patch("backend.explanation.llm_generator.GROQ_API_KEY", "")
    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_1", "env_gemini_key_1")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_2", "env_gemini_key_2")
    def test_get_explanation_fallback_to_gemini_key_1(self, mock_gemini: MagicMock) -> None:
        """Tests fallback to GEMINI_API_KEY_1 when no user key is provided."""
        mock_gemini.return_value = "Gemini key 1 response"
        result = get_explanation(prompt="Analyze move")
        self.assertEqual(result, "Gemini key 1 response")
        mock_gemini.assert_called_once_with("Analyze move", "env_gemini_key_1")

    @patch("backend.explanation.llm_generator.GROQ_API_KEY", "")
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

    @patch("backend.explanation.llm_generator.GROQ_API_KEY", "")
    @patch("backend.explanation.llm_generator.call_gemini")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_1", "")
    @patch("backend.explanation.llm_generator.GEMINI_API_KEY_2", "")
    def test_get_explanation_all_fail_returns_none(self, mock_gemini: MagicMock) -> None:
        """Tests that get_explanation returns None when no keys are available."""
        result = get_explanation(prompt="Analyze move")
        self.assertIsNone(result)

    def test_build_llm_prompt_black_move(self) -> None:
        """build_llm_prompt for Black move e5 contains 'Black played', does not contain
        any concept id, and contains 'not yet played' when pv and fen_before are given."""
        fen_before = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
        delta = compute_position_delta(fen_before, "e7e5")
        concept = ConceptMatch(
            concept_id="custom_secret_concept_id",
            confidence="high",
            evidence=[],
        )
        sf_before = StockfishResult(
            eval=0.2,
            best_move="e5",
            pv=["e7e5", "g1f3"],
            depth=18,
            mate_in=None,
        )
        sf_after = StockfishResult(
            eval=0.3,
            best_move="",
            pv=[],
            depth=18,
            mate_in=None,
        )

        prompt = build_llm_prompt(
            delta=delta,
            concepts=[concept],
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification="BEST",
            player_level="intermediate",
            fen_before=fen_before,
        )

        self.assertIn("Black played", prompt)
        self.assertNotIn("custom_secret_concept_id", prompt)
        self.assertIn("not yet played", prompt)

    def test_build_llm_prompt_requirements(self) -> None:
        """Tests the new build_llm_prompt rules:
        - the prompt never contains ' you '
        - with delta.forks_created=['x'] and pins_created=['y'], neither word nor their text appears in the prompt
        - a Black move says 'Black played' and a White move says 'White played'
        - the continuation contains at most 3 SAN moves
        - label BEST makes the prompt contain 'the engine's top choice'
        """
        fen_black = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
        delta_black = compute_position_delta(fen_black, "e7e5")
        delta_black.forks_created = ["x"]
        delta_black.pins_created = ["y"]

        sf_before = StockfishResult(
            eval=0.2,
            best_move="e5",
            pv=["e7e5", "g1f3", "b8c6", "f1b5", "a7a6"],
            depth=18,
            mate_in=None,
        )
        sf_after = StockfishResult(
            eval=0.3,
            best_move="",
            pv=[],
            depth=18,
            mate_in=None,
        )

        prompt_black = build_llm_prompt(
            delta=delta_black,
            concepts=[],
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification="BEST",
            player_level="intermediate",
            fen_before=fen_black,
        )

        # 1. the prompt never contains " you "
        self.assertNotIn(" you ", prompt_black)
        facts_lines = [l for l in prompt_black.split("\n") if l.startswith("- ") and not l.startswith("- The engine's line")]
        for fl in facts_lines:
            self.assertNotIn("you", fl.lower())

        # 2. with delta.forks_created and pins_created set, neither word nor their text appears in the prompt facts
        fork_text = "knight fork on c7"
        pin_text = "bishop pin on d4"
        delta_black.forks_created = [fork_text]
        delta_black.pins_created = [pin_text]
        prompt_with_tactics = build_llm_prompt(
            delta=delta_black,
            concepts=[],
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification="BEST",
            player_level="intermediate",
            fen_before=fen_black,
        )
        self.assertNotIn(fork_text, prompt_with_tactics)
        self.assertNotIn(pin_text, prompt_with_tactics)
        self.assertNotIn("creates a fork", prompt_with_tactics)
        self.assertNotIn("creates a pin", prompt_with_tactics)
        tactics_facts = [l for l in prompt_with_tactics.split("\n") if l.startswith("- ") and not l.startswith("- The engine's line")]
        for fl in tactics_facts:
            self.assertNotIn("fork", fl.lower())
            self.assertNotIn("pin", fl.lower())

        # 3. a Black move says "Black played" and a White move says "White played"
        self.assertIn("Black played", prompt_black)

        fen_white = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        delta_white = compute_position_delta(fen_white, "e2e4")
        prompt_white = build_llm_prompt(
            delta=delta_white,
            concepts=[],
            stockfish_before=sf_before,
            stockfish_after=sf_after,
            classification="BEST",
            player_level="intermediate",
            fen_before=fen_white,
        )
        self.assertIn("White played", prompt_white)

        # 4. the continuation contains at most 3 SAN moves
        self.assertIn("The engine's line from the position before the move starts:", prompt_black)
        cont_line = [l for l in prompt_black.split("\n") if "The engine's line from the position" in l][0]
        self.assertNotIn("Bb5", cont_line)
        self.assertNotIn("a6", cont_line)

        # 5. label BEST makes the prompt contain "the engine's top choice"
        self.assertIn("the engine's top choice", prompt_black)


    def test_eval_phrase(self) -> None:
        """Tests _eval_phrase mapping logic."""
        self.assertEqual(_eval_phrase(999.0), "a forced checkmate for White")
        self.assertEqual(_eval_phrase(-950.0), "a forced checkmate for Black")
        self.assertEqual(_eval_phrase(0.0), "roughly equal")
        self.assertEqual(_eval_phrase(0.2), "roughly equal")
        self.assertEqual(_eval_phrase(-0.25), "roughly equal")
        self.assertEqual(_eval_phrase(0.5), "a slight edge for White")
        self.assertEqual(_eval_phrase(-0.7), "a slight edge for Black")
        self.assertEqual(_eval_phrase(1.2), "a clear edge for White")
        self.assertEqual(_eval_phrase(-1.5), "a clear edge for Black")
        self.assertEqual(_eval_phrase(3.0), "a big advantage for White")
        self.assertEqual(_eval_phrase(-3.5), "a big advantage for Black")
        self.assertEqual(_eval_phrase(5.0), "a winning advantage for White")
        self.assertEqual(_eval_phrase(-6.0), "a winning advantage for Black")


if __name__ == "__main__":
    unittest.main()


