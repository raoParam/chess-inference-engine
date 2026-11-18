"""Concept Matcher Engine.

Layer: Layer 2 — Inference
Responsibility: Maps objective board observations (PositionDelta) and engine metrics (StockfishResult)
to human-understandable chess concepts (ConceptMatch) defined in declarative JSON knowledge bases,
enhanced with famous checkmate and tactical pattern recognition.
"""

import json
import os
import re
from typing import Any, Dict, List, Optional, Set

from backend.config import SACRIFICE_COMPENSATION_THRESHOLD
from backend.engine.tactical_patterns import detect_checkmate_pattern
from backend.models import ConceptMatch, PositionDelta, StockfishResult

LIST_FIELDS: Set[str] = {
    "new_attackers_on_moved_piece",
    "new_pieces_attacked_by_move",
    "pieces_losing_defenders",
    "pieces_gaining_defenders",
    "pins_created",
    "forks_created",
    "discoveries_created",
    "skewers_created",
    "opened_files",
    "closed_files",
    "new_isolated_pawns",
    "new_doubled_pawns",
    "new_passed_pawns",
}

IMPORTANCE_ORDER: Dict[str, int] = {
    "critical": 3,
    "high": 2,
    "medium": 1,
    "low": 0,
}

CONFIDENCE_ORDER: Dict[str, int] = {
    "high": 3,
    "medium": 2,
    "low": 1,
}

KNOWLEDGE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "knowledge")
)


def _load_knowledge_base() -> List[Dict[str, Any]]:
    """Loads all concept definitions from JSON files in the knowledge directory."""
    concepts: List[Dict[str, Any]] = []
    for fname in ["tactics.json", "development.json"]:
        fpath = os.path.join(KNOWLEDGE_DIR, fname)
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    concepts.extend(data)
    return concepts


def evaluate_condition(
    condition_str: str,
    delta: PositionDelta,
    stockfish: Optional[StockfishResult] = None,
) -> bool:
    """Evaluates a single condition string against PositionDelta and StockfishResult."""
    cond_trimmed = condition_str.strip()

    # Special Stockfish condition for compensated sacrifice detection
    if cond_trimmed == "stockfish_eval_positive_after":
        if stockfish is None:
            return False
        return stockfish.eval > -SACRIFICE_COMPENSATION_THRESHOLD

    match = re.match(r"^([a-zA-Z0-9_]+)\s*(==|>|<)\s*(.+)$", cond_trimmed)
    if not match:
        return False

    left_name, op, right_raw = match.group(1), match.group(2), match.group(3).strip()

    # Resolve left value
    if left_name in LIST_FIELDS:
        list_attr = getattr(delta, left_name, [])
        left_val: Any = len(list_attr) if list_attr is not None else 0
        if right_raw.lower() in ("true", "false"):
            right_raw = "1" if right_raw.lower() == "true" else "0"
    else:
        left_val = getattr(delta, left_name, None)

    # Resolve right value
    right_val: Any
    if right_raw.lower() == "true":
        right_val = True
    elif right_raw.lower() == "false":
        right_val = False
    elif right_raw.lower() in ("none", "null"):
        right_val = None
    elif re.match(r"^-?\d+$", right_raw):
        right_val = int(right_raw)
    elif hasattr(delta, right_raw):
        if right_raw in LIST_FIELDS:
            r_list = getattr(delta, right_raw, [])
            right_val = len(r_list) if r_list is not None else 0
        else:
            right_val = getattr(delta, right_raw, None)
    else:
        right_val = right_raw

    # Perform comparison
    if op == "==":
        return left_val == right_val

    if left_val is None or right_val is None:
        return False

    if op == ">":
        return left_val > right_val
    if op == "<":
        return left_val < right_val

    return False


def compute_confidence(
    required_met: bool,
    supporting_met_count: int,
    disqualifiers_present: List[str],
) -> Optional[str]:
    """Calculates concept match confidence: 'high', 'medium', 'low', or None."""
    if not required_met:
        return None
    if disqualifiers_present:
        return "low"
    if supporting_met_count >= 1:
        return "high"
    return "medium"


def match_concepts(
    delta: PositionDelta,
    stockfish: Optional[StockfishResult] = None,
    fen_before: Optional[str] = None,
) -> List[ConceptMatch]:
    """Evaluates all knowledge base concepts against PositionDelta and StockfishResult.

    Inputs:
        delta: PositionDelta representing factual board changes.
        stockfish: Optional StockfishResult representing engine evaluation.
        fen_before: Optional FEN string to check historical checkmate patterns.

    Outputs:
        List[ConceptMatch] sorted by concept importance (critical -> high -> medium)
        and match confidence (high -> medium -> low).
    """
    matched_items: List[tuple[ConceptMatch, int, int]] = []

    # 1. Check for famous tactical & checkmate patterns
    if fen_before is not None:
        pattern = detect_checkmate_pattern(fen_before, delta.move_uci, delta)
        if pattern is not None:
            pat_id, pat_name, pat_desc = pattern
            match_obj = ConceptMatch(
                concept_id=pat_id,
                confidence="high",
                evidence=[f"Pattern detected: {pat_name} ({pat_desc})"],
                disqualifiers_present=[],
            )
            matched_items.append((match_obj, 3, 3))

    # 2. Declarative JSON concept matching
    concepts = _load_knowledge_base()
    for concept in concepts:
        # Avoid duplicate pattern ID if already matched above
        if any(item[0].concept_id == concept["id"] for item in matched_items):
            continue

        conditions = concept.get("conditions", {})
        required = conditions.get("required", [])
        supporting = conditions.get("supporting", [])
        disqualifiers = conditions.get("disqualifiers", [])

        # Evaluate required conditions
        required_met = all(evaluate_condition(c, delta, stockfish) for c in required)
        if not required_met:
            continue

        # Evaluate supporting and disqualifying conditions
        supporting_met = [c for c in supporting if evaluate_condition(c, delta, stockfish)]
        disqualifiers_met = [c for c in disqualifiers if evaluate_condition(c, delta, stockfish)]

        confidence = compute_confidence(required_met, len(supporting_met), disqualifiers_met)
        if confidence is None:
            continue

        evidence = [c for c in required] + supporting_met
        match_obj = ConceptMatch(
            concept_id=concept["id"],
            confidence=confidence,
            evidence=evidence,
            disqualifiers_present=disqualifiers_met,
        )

        imp_score = IMPORTANCE_ORDER.get(concept.get("importance", "medium"), 1)
        conf_score = CONFIDENCE_ORDER.get(confidence, 1)

        matched_items.append((match_obj, imp_score, conf_score))

    # Sort descending by importance score, then confidence score
    matched_items.sort(key=lambda item: (item[1], item[2]), reverse=True)

    return [item[0] for item in matched_items]
