"""Deterministic access to original draft coaching vocabulary and examples."""

import json
from functools import lru_cache
from pathlib import Path

from backend.evidence.types import MotifEvidence, MoveEffect, StaticFinding, Story

ROOT = Path(__file__).resolve().parents[1] / "knowledge"


@lru_cache(maxsize=2)
def _read(filename: str) -> list[dict]:
    return json.loads((ROOT / filename).read_text(encoding="utf-8"))


def finding_id(finding: MotifEvidence | StaticFinding | MoveEffect | None) -> str | None:
    if isinstance(finding, MotifEvidence):
        return finding.motif_id
    if isinstance(finding, StaticFinding):
        return finding.feature_id
    if isinstance(finding, MoveEffect):
        return finding.effect_id
    return None


def terms_for(story: Story) -> list[dict]:
    identifiers = [finding_id(finding) for finding in [story.main, *story.support]]
    terms = {entry["id"]: entry for entry in _read("chess_terms.json")}
    return [terms[key] for key in dict.fromkeys(identifiers) if key in terms]


def examples_for(story: Story, k: int = 2) -> list[dict]:
    identifier = finding_id(story.main)
    examples = _read("style_examples.json")
    ranked = sorted(examples, key=lambda item: (
        not (identifier and item["story"]["motif_id"] == identifier),
        item["story"]["type"] != story.type,
        item["story"]["classification"] != story.classification,
    ))
    return ranked[:max(0, k)]
