"""LLM-assisted Explanation Generator.

Layer: Layer 4 — Explanation
Responsibility: Calls an external LLM API (Claude Haiku) to generate conversational,
personalized coaching explanations and lessons based on grounded PositionDelta facts,
Stockfish data, and inferred chess concepts, with silent fallback to deterministic templates.
"""

import json
from typing import List, Optional, Tuple
import urllib.request
import urllib.error

from backend.config import GEMINI_API_KEY_1, GEMINI_API_KEY_2, LLM_API_URL
from backend.models import ConceptMatch, PositionDelta, StockfishResult


def build_llm_prompt(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult,
    classification: str,
    player_level: str,
) -> str:
    """Builds the structured text prompt for the LLM chess coach."""
    # Build facts list
    facts: List[str] = []
    if delta.moved_piece_attacked:
        facts.append(f"{delta.piece_moved} on {delta.to_square} is attacked")
    if delta.moved_piece_defender_count_after == 0 and delta.moved_piece_attacked:
        facts.append(f"{delta.piece_moved} has no defenders")
    if delta.material_delta != 0:
        facts.append(f"material changed by {delta.material_delta / 100:.1f} pawns")
    if delta.forks_created:
        facts.append(f"fork created on {delta.forks_created[0]}")
    if delta.pins_created:
        facts.append(f"pin created: {delta.pins_created[0]}")
    if delta.is_check:
        facts.append("move delivers check")

    if not facts:
        facts.append(f"{delta.piece_moved} moved from {delta.from_square} to {delta.to_square}")

    facts_formatted = "\n".join(f"{i + 1}. {f}" for i, f in enumerate(facts))
    concept_ids = ", ".join(c.concept_id for c in concepts) if concepts else "none"
    pv_str = " ".join(stockfish_before.pv[:4]) if stockfish_before.pv else "none"

    return f"""You are a chess coach explaining a move to a {player_level} player.

Move: {delta.move_san}
Classification: {classification}

Engine data:
- Evaluation before: {stockfish_before.eval:+.2f}
- Evaluation after: {stockfish_after.eval:+.2f}
- Best move: {stockfish_before.best_move}
- Continuation: {pv_str}

Observed facts:
{facts_formatted}

Matched chess concepts: {concept_ids}

Instructions:
Write exactly 2-3 sentences explaining what happened and why it matters.
Focus on cause and effect. Use plain language for a {player_level} player.
End with one line starting with "Lesson:" containing a reusable chess principle.
Do not mention centipawns. Do not invent facts not listed above."""


def call_anthropic(prompt: str, api_key: str) -> Optional[str]:
    """Calls Anthropic Claude REST endpoint directly via urllib with silent fallback to None.

    Inputs:
        prompt: Structured prompt text.
        api_key: Anthropic API key.

    Outputs:
        Optional[str]: Extracted text response from Claude; None on ANY failure.
    """
    if not api_key or not prompt:
        return None

    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 300,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
    }

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    try:
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            LLM_API_URL,
            data=data_bytes,
            headers=headers,
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            content_blocks = res_json.get("content", [])
            if not content_blocks:
                return None

            text = content_blocks[0].get("text", "")
            return text if text else None

    except Exception:
        # Never raise exceptions during LLM calls — fallback gracefully
        return None


def call_gemini(prompt: str, api_key: str) -> Optional[str]:
    """Calls Google Gemini REST endpoint directly via urllib with silent fallback to None.

    Inputs:
        prompt: Structured prompt text.
        api_key: Google Gemini API key.

    Outputs:
        Optional[str]: Extracted text response from Gemini; None on ANY failure.
    """
    if not api_key or not prompt:
        return None

    endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }
    headers = {
        "x-goog-api-key": api_key,
        "content-type": "application/json",
    }

    try:
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers=headers,
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)

            candidates = res_json.get("candidates", [])
            if not candidates:
                return None

            content = candidates[0].get("content", {})
            parts = content.get("parts", [])
            if not parts:
                return None

            text = parts[0].get("text", "")
            return text if text else None

    except Exception:
        # Never raise exceptions during LLM calls — fallback gracefully
        return None


def get_explanation(
    prompt: str,
    user_api_key: Optional[str] = None,
    user_provider: Optional[str] = None,
) -> Optional[str]:
    """Retrieves an AI explanation adhering to provider priority and fallback rules.

    Priority order:
    1. If user_api_key is provided: call matching provider (call_gemini if user_provider == "gemini",
       existing Anthropic caller if user_provider == "anthropic" or None). Return result if not None.
    2. Else try call_gemini(prompt, GEMINI_API_KEY_1). Return result if not None.
    3. Else try call_gemini(prompt, GEMINI_API_KEY_2). Return result if not None.
    4. Else return None (caller falls back to deterministic templates).

    Each step only proceeds to the next if the previous returned None (already-failed or empty).
    """
    if not prompt:
        return None

    # Step 1: User-supplied API key
    if user_api_key:
        provider = (user_provider or "anthropic").lower().strip()
        if provider == "gemini":
            result = call_gemini(prompt, user_api_key)
        else:
            result = call_anthropic(prompt, user_api_key)

        if result is not None:
            return result

    # Step 2: Primary Gemini API key from environment
    if GEMINI_API_KEY_1:
        result = call_gemini(prompt, GEMINI_API_KEY_1)
        if result is not None:
            return result

    # Step 3: Secondary Gemini API key from environment
    if GEMINI_API_KEY_2:
        result = call_gemini(prompt, GEMINI_API_KEY_2)
        if result is not None:
            return result

    # Step 4: Fallback to None
    return None


def generate_with_llm(
    delta: PositionDelta,
    concepts: List[ConceptMatch],
    stockfish_before: StockfishResult,
    stockfish_after: StockfishResult,
    classification: str,
    player_level: str,
    api_key: str,
) -> Optional[Tuple[str, str]]:
    """Calls Anthropic Claude Haiku to generate explanations with silent fallback to None.

    Inputs:
        delta: PositionDelta factual observations.
        concepts: List of ConceptMatch objects.
        stockfish_before: StockfishResult before move.
        stockfish_after: StockfishResult after move.
        classification: Move classification label.
        player_level: Target player level.
        api_key: Anthropic API key.

    Outputs:
        Optional Tuple of (explanation, lesson) if call succeeds; None on ANY failure.
    """
    if not api_key:
        return None

    prompt = build_llm_prompt(
        delta=delta,
        concepts=concepts,
        stockfish_before=stockfish_before,
        stockfish_after=stockfish_after,
        classification=classification,
        player_level=player_level,
    )

    text = call_anthropic(prompt, api_key)
    if not text:
        return None

    if "Lesson:" in text:
        parts = text.split("Lesson:", 1)
        explanation = parts[0].strip()
        lesson = parts[1].strip()
    else:
        explanation = text.strip()
        lesson = ""

    return explanation, lesson


