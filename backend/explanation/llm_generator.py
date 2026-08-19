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

from backend.config import LLM_API_URL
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

    except Exception:
        # Never raise exceptions during LLM calls — fallback gracefully
        return None
