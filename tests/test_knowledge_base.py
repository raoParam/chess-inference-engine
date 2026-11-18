"""Unit tests for the JSON Knowledge Base.

Layer: Testing
Responsibility: Validates schema completeness, condition syntax, and cross-file template alignment
for tactics.json, development.json, and templates.json.
"""

import json
import os
import re
import sys
import unittest
from typing import Any, Dict, List, Set

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

ALLOWED_FIELDS: Set[str] = {
    "piece_moved",
    "from_square",
    "to_square",
    "captured_piece",
    "new_attackers_on_moved_piece",
    "new_pieces_attacked_by_move",
    "pieces_losing_defenders",
    "pieces_gaining_defenders",
    "opened_files",
    "closed_files",
    "mobility_delta",
    "king_safety_delta",
    "material_delta",
    "pins_created",
    "forks_created",
    "discoveries_created",
    "skewers_created",
    "checks_available",
    "moved_piece_attacked",
    "moved_piece_attacker_value",
    "moved_piece_defender_count_after",
    "piece_moved_value",
    "new_isolated_pawns",
    "new_doubled_pawns",
    "new_passed_pawns",
    "is_check",
    "is_checkmate",
    "is_castling",
    "is_en_passant",
    "is_promotion",
}

KNOWLEDGE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "backend", "knowledge")
)


SPECIAL_CONDITIONS: Set[str] = {
    "stockfish_eval_positive_after",
}


class TestKnowledgeBase(unittest.TestCase):
    """Test suite validating JSON Knowledge Base rules and schemas."""

    def setUp(self) -> None:
        tactics_path = os.path.join(KNOWLEDGE_DIR, "tactics.json")
        development_path = os.path.join(KNOWLEDGE_DIR, "development.json")
        templates_path = os.path.join(KNOWLEDGE_DIR, "templates.json")

        self.assertTrue(os.path.exists(tactics_path), f"Missing {tactics_path}")
        self.assertTrue(os.path.exists(development_path), f"Missing {development_path}")
        self.assertTrue(os.path.exists(templates_path), f"Missing {templates_path}")

        with open(tactics_path, "r", encoding="utf-8") as f:
            self.tactics: List[Dict[str, Any]] = json.load(f)

        with open(development_path, "r", encoding="utf-8") as f:
            self.development: List[Dict[str, Any]] = json.load(f)

        with open(templates_path, "r", encoding="utf-8") as f:
            self.templates: Dict[str, Any] = json.load(f)

    def _validate_concept_schema(self, concept: Dict[str, Any], filename: str) -> None:
        cid = concept.get("id", "UNKNOWN")

        # Required top-level keys
        for key in ["id", "category", "name", "conditions", "confidence_rules", "importance", "templates", "lesson"]:
            self.assertIn(key, concept, f"Concept '{cid}' in {filename} missing key '{key}'")
            self.assertTrue(concept[key], f"Concept '{cid}' in {filename} has empty '{key}'")

        # Conditions structure
        conds = concept["conditions"]
        self.assertIn("required", conds, f"Concept '{cid}' missing 'conditions.required'")
        self.assertIsInstance(conds["required"], list, f"'conditions.required' in '{cid}' must be a list")
        self.assertGreater(len(conds["required"]), 0, f"'conditions.required' in '{cid}' cannot be empty")

        # Confidence rules structure
        rules = concept["confidence_rules"]
        for level in ["high", "medium", "low"]:
            self.assertIn(level, rules, f"Concept '{cid}' missing confidence_rule '{level}'")

        # Templates structure
        tmpls = concept["templates"]
        for level in ["beginner", "intermediate", "advanced"]:
            self.assertIn(level, tmpls, f"Concept '{cid}' missing template level '{level}'")
            self.assertTrue(tmpls[level], f"Concept '{cid}' template '{level}' is empty")

    def _validate_condition_fields(self, condition_str: str, cid: str) -> None:
        cond_trimmed = condition_str.strip()
        if cond_trimmed in SPECIAL_CONDITIONS:
            return

        # Operator regex: "field == value", "field > value", "field < value"
        match = re.match(r"^([a-zA-Z0-9_]+)\s*(==|>|<)\s*(.+)$", cond_trimmed)
        self.assertIsNotNone(
            match,
            f"Condition '{condition_str}' in concept '{cid}' does not match allowed operator formats.",
        )
        left_field = match.group(1)
        self.assertIn(
            left_field,
            ALLOWED_FIELDS,
            f"Left field '{left_field}' in condition '{condition_str}' of concept '{cid}' is not an allowed PositionDelta field.",
        )

        right_val = match.group(3).strip()
        # If right side is another field name (letters and underscores only, not numbers/bools/None/piece/square)
        if (
            re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", right_val)
            and right_val not in ["true", "false", "None", "queen", "king", "rook", "bishop", "knight", "pawn"]
            and not re.match(r"^[a-h][1-8]$", right_val)
        ):
            self.assertIn(
                right_val,
                ALLOWED_FIELDS,
                f"Right field '{right_val}' in condition '{condition_str}' of concept '{cid}' is not an allowed PositionDelta field.",
            )

    def test_tactics_schema_and_conditions(self) -> None:
        """Validates all entries in tactics.json."""
        self.assertGreaterEqual(len(self.tactics), 5)
        for concept in self.tactics:
            self._validate_concept_schema(concept, "tactics.json")
            for group in ["required", "supporting", "disqualifiers"]:
                for cond in concept["conditions"].get(group, []):
                    self._validate_condition_fields(cond, concept["id"])

    def test_development_schema_and_conditions(self) -> None:
        """Validates all entries in development.json."""
        self.assertGreaterEqual(len(self.development), 6)
        for concept in self.development:
            self._validate_concept_schema(concept, "development.json")
            for group in ["required", "supporting", "disqualifiers"]:
                for cond in concept["conditions"].get(group, []):
                    self._validate_condition_fields(cond, concept["id"])

    def test_templates_alignment(self) -> None:
        """Validates templates.json aligns with all concept IDs and includes fallback."""
        self.assertIn("fallback", self.templates)
        for level in ["beginner", "intermediate", "advanced"]:
            self.assertIn(level, self.templates["fallback"])

        all_concept_ids = [c["id"] for c in self.tactics] + [c["id"] for c in self.development]
        for cid in all_concept_ids:
            self.assertIn(
                cid,
                self.templates,
                f"templates.json missing matching entry for concept '{cid}'",
            )
            for level in ["beginner", "intermediate", "advanced"]:
                self.assertIn(
                    level,
                    self.templates[cid],
                    f"templates.json['{cid}'] missing level '{level}'",
                )


if __name__ == "__main__":
    unittest.main()
