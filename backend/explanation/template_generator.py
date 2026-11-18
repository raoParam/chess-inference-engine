"""Deterministic Template Explanation Generator.

Layer: Layer 4 — Explanation
Responsibility: Formats and personalizes plain-text coaching explanations and lessons
from pre-authored concept templates based on PositionDelta facts and player skill level.
"""

from collections import defaultdict
import json
import os
from typing import Any, Dict, List, Optional, Tuple

from backend.explanation.level_adapter import adapt_lesson
from backend.explanation.refutation import continuation_facts, refutation_facts
from backend.inference.classifier import get_best_move_explanation
from backend.models import ConceptMatch, PositionDelta, StockfishResult

_TEMPLATE_CACHE: Optional[Dict[str, Dict[str, str]]] = None
_LESSON_CACHE: Optional[Dict[str, str]] = None

KNOWLEDGE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "knowledge")
)

FALLBACK_LESSON = "Always check what changed on the board before and after your move."


class _SafeDict(defaultdict):
    """A dictionary that returns '?' for any missing key during string formatting."""
    def __missing__(self, key: str) -> str:
        return "?"


def load_templates() -> Dict[str, Dict[str, str]]:
    """Loads templates.json once and caches it in memory."""
    global _TEMPLATE_CACHE
    if _TEMPLATE_CACHE is None:
        templates_path = os.path.join(KNOWLEDGE_DIR, "templates.json")
        if os.path.exists(templates_path):
            with open(templates_path, "r", encoding="utf-8") as f:
                _TEMPLATE_CACHE = json.load(f)
        else:
            _TEMPLATE_CACHE = {}
    return _TEMPLATE_CACHE


def _load_lessons() -> Dict[str, str]:
    """Loads concept lessons from tactics.json and development.json and caches them."""
    global _LESSON_CACHE
    if _LESSON_CACHE is None:
        _LESSON_CACHE = {}
        for fname in ["tactics.json", "development.json"]:
            fpath = os.path.join(KNOWLEDGE_DIR, fname)
            if os.path.exists(fpath):
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        for item in data:
                            cid = item.get("id")
                            lesson = item.get("lesson")
                            if cid and lesson:
                                _LESSON_CACHE[cid] = lesson
    return _LESSON_CACHE


def format_eval_delta(delta: float) -> str:
    """Formats an evaluation delta float into plain English.

    Examples:
        +4.3 -> "improved by 4.3 pawns"
        -4.3 -> "dropped by 4.3 pawns"
        0.0  -> "unchanged"
    """
    if abs(delta) < 0.05:
        return "unchanged"
    if delta > 0:
        return f"improved by {abs(delta):.1f} pawns"
    return f"dropped by {abs(delta):.1f} pawns"


def generate_explanation(
    concepts: List[ConceptMatch],
    delta: PositionDelta,
    stockfish: StockfishResult,
    classification: str,
    eval_delta: float,
    stockfish_before: Optional[StockfishResult] = None,
    player_level: Optional[str] = None,
    fen_before: Optional[str] = None,
    cause_facts: Optional[Tuple[List[str], List[str]]] = None,
) -> Tuple[str, str]:
    """Generates a deterministic coaching explanation and actionable lesson.

    Inputs:
        concepts: List of ConceptMatch objects sorted by importance and confidence.
        delta: PositionDelta factual observations.
        stockfish: StockfishResult after the move.
        classification: Move classification label (e.g. 'BLUNDER', 'BEST').
        eval_delta: Evaluation change in pawns.
        stockfish_before: Optional StockfishResult before the move.
        player_level: Coaching tier ('beginner', 'intermediate', 'advanced').
        fen_before: Optional FEN string prior to the move.
        cause_facts: Optional verified refutation and best move facts.

    Outputs:
        Tuple of (explanation_text, lesson_text).
    """
    templates = load_templates()
    lessons = _load_lessons()

    if player_level and player_level.lower() in ("beginner", "intermediate", "advanced"):
        level = player_level.lower()
    else:
        level = "intermediate"

    # Attacker name formatting
    attacker_raw = (
        delta.new_attackers_on_moved_piece[0]
        if delta.new_attackers_on_moved_piece
        else "an enemy piece"
    )
    attacker_clean = attacker_raw.replace("_", " ") if "_" in attacker_raw else attacker_raw

    # Best move resolution
    best_move = stockfish_before.best_move if stockfish_before and stockfish_before.best_move else stockfish.best_move
    best_move_clean = best_move if best_move else "a safer alternative"
    best_move_why = get_best_move_explanation(best_move_clean)

    # Build substitution mapping
    variables: Dict[str, Any] = {
        "piece": delta.piece_moved,
        "square": delta.to_square,
        "from_square": delta.from_square,
        "attacker": attacker_clean,
        "attacker_square": attacker_raw.split("_")[-1] if "_" in attacker_raw else "?",
        "defender_count": str(delta.moved_piece_defender_count_after),
        "best_move": best_move_clean,
        "best_move_explanation": best_move_why,
        "eval_delta": format_eval_delta(eval_delta),
    }

    safe_vars = _SafeDict(str, variables)

    NEGATIVE_CONCEPTS = {
        "hanging_piece",
        "removal_of_defender",
        "premature_queen_movement",
        "repeated_piece_movement",
        "failure_to_develop",
        "isolated_pawn",
        "weakened_king_shelter",
    }

    # Select concept and lesson aligned with classification
    is_suboptimal = classification.upper() in ("BLUNDER", "MISTAKE", "INACCURACY", "MISS")

    if is_suboptimal:
        # Prioritize negative diagnostic concepts
        neg_candidates = [c for c in concepts if c.concept_id in NEGATIVE_CONCEPTS]
        top_concept = neg_candidates[0] if neg_candidates else (concepts[0] if concepts else None)
    else:
        # For positive moves (BEST, GREAT, GOOD, BRILLIANT), exclude negative concepts
        pos_candidates = [c for c in concepts if c.concept_id not in NEGATIVE_CONCEPTS]
        top_concept = pos_candidates[0] if pos_candidates else None

    concept_id = top_concept.concept_id if top_concept else None

    if concept_id and concept_id in templates and level in templates[concept_id]:
        template_str = templates[concept_id][level]
        explanation = template_str.format_map(safe_vars)
        raw_lesson = lessons.get(concept_id, FALLBACK_LESSON)
    else:
        template_str = templates.get("fallback", {}).get(level, "Evaluation shifted by {eval_delta}.")
        explanation = template_str.format_map(safe_vars)
        raw_lesson = FALLBACK_LESSON

    import re
    explanation = re.sub(r"\s*(?:Better was|Preferred was|Safer was|The engine recommends)\s+[^\.\n]+\.?", "", explanation, flags=re.IGNORECASE).strip()

    # Causal refutation: explain what opponent can do next
    if is_suboptimal:
        if cause_facts is None and fen_before and stockfish.pv:
            cause_facts = refutation_facts(fen_before, delta.move_uci, stockfish.pv, stockfish_before.pv if stockfish_before else [])
        if cause_facts and cause_facts[0]:
            ref_parts = [cause_facts[0][0]]
            if len(cause_facts[0]) > 1:
                second = cause_facts[0][1]
                if "wins material" in second or "forced checkmate" in second:
                    ref_parts.append(second)
            ref_text = " ".join(ref_parts).strip()
            if ref_text and ref_text.lower() not in explanation.lower():
                explanation = f"{explanation.rstrip('.')} {ref_text.rstrip('.')}."
    elif classification.upper() in ("BRILLIANT", "GREAT", "BEST", "EXCELLENT"):
        if fen_before and stockfish.pv:
            c_facts = continuation_facts(fen_before, delta.move_uci, stockfish.pv)
            if c_facts and c_facts[0].lower() not in explanation.lower():
                explanation = f"{explanation.rstrip('.')} {c_facts[0].rstrip('.')}."

    # For inaccurate, mistaken, or blundering moves, append the concrete alternative without contradiction
    played_san = delta.move_san.strip().lower() if delta.move_san else ""
    played_uci = delta.move_uci.strip().lower() if delta.move_uci else ""
    best_clean_lower = best_move_clean.strip().lower()

    is_distinct_alternative = (
        best_clean_lower
        and best_clean_lower not in (played_san, played_uci, "a safer alternative", "?")
    )

    if is_suboptimal and is_distinct_alternative and "instead," not in explanation.lower():
        why_sentence = best_move_why.strip()
        if why_sentence:
            why_clean = why_sentence[0].lower() + why_sentence[1:] if len(why_sentence) > 1 else why_sentence
            if not why_clean.endswith("."):
                why_clean += "."
            explanation = f"{explanation.rstrip('.')} Instead, {best_move_clean} was stronger because {why_clean}"

    lesson = adapt_lesson(raw_lesson, level)
    return explanation, lesson

    lesson = adapt_lesson(raw_lesson, level)
    return explanation, lesson
