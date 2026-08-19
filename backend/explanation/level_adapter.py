"""Player Skill Level Adapter.

Layer: Layer 4 — Explanation
Responsibility: Maps player Elo ratings to skill level buckets (beginner, intermediate, advanced)
and adapts coaching text and lessons to match appropriate terminology complexity.
"""

from typing import Dict

JARGON_REPLACEMENTS_BEGINNER: Dict[str, str] = {
    "tempo": "time and initiative",
    "principle variation": "best sequence of moves",
    "outpost": "strong secure square",
    "fianchetto": "long diagonal bishop placement",
    "prophylaxis": "preventing your opponent's plan",
    "overloaded piece": "piece trying to defend too many things",
    "zwischenzug": "in-between move",
}


def estimate_level_from_elo(elo: int) -> str:
    """Estimates player coaching tier from numerical Elo rating.

    Buckets:
        0 - 999:    'beginner'
        1000 - 1599: 'intermediate'
        1600+:       'advanced'
    """
    if elo < 1000:
        return "beginner"
    if elo < 1600:
        return "intermediate"
    return "advanced"


def adapt_lesson(lesson: str, player_level: str) -> str:
    """Adapts a coaching lesson string to the target player level.

    Inputs:
        lesson: Original lesson text.
        player_level: 'beginner', 'intermediate', or 'advanced'.

    Outputs:
        Adapted lesson string adjusted for technical vocabulary.
    """
    if not lesson:
        return ""

    level = player_level.lower() if player_level else "intermediate"

    if level == "beginner":
        adapted = lesson
        for jargon, simplified in JARGON_REPLACEMENTS_BEGINNER.items():
            adapted = adapted.replace(jargon, simplified)
            adapted = adapted.replace(jargon.capitalize(), simplified.capitalize())
        return adapted

    return lesson
