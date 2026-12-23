"""Report legal golden fixtures and the motifs detected in each verified line."""

import argparse
import json
import re
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.evidence.motifs.registry import _DETECTORS, run_all
from backend.evidence.motifs.mates import EDGE_EXAMPLES, SHAPES
from backend.evidence.pack import EvidencePackSchema
from backend.evidence.types import EvidencePack, Line, Threat
from backend.evidence.verify import verify_pack
from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id
from backend.explanation.compose import compose_from_story
from backend.explanation.guard import guard_verdict


def cases() -> list[dict]:
    return [json.loads(row) for row in (ROOT / "tests/golden/cases.jsonl").read_text(encoding="utf-8").splitlines() if row.strip()]


REAL_CASES = ("nxd5_fried_liver", "exd4_open_efile")


def real_cases() -> list[dict]:
    """Load the exact verified packs exported by the game's debug endpoint."""
    result = []
    for identifier in REAL_CASES:
        path = ROOT / "tests/golden/real" / f"{identifier}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            data = data.get("debug", data)
            result.append({**data.get("verified_pack", data), "id": identifier})
    return result


def pack_case(case: dict):
    if case.get("id") in REAL_CASES:
        def line(item):
            return Line(item.get("cp"), item.get("mate"), item["depth"], list(item["pv"]))
        threat = case.get("threat")
        return EvidencePack(case["fen_before"], case["move_uci"], case["engine"], case["depth_reached"],
                            [line(item) for item in case["before_lines"]], [line(item) for item in case["after_lines"]],
                            Threat(threat["fen"], line(threat["line"])) if threat else None,
                            case.get("history_uci", []), case.get("player_level", "intermediate"), case.get("player_rating"))
    pack = EvidencePackSchema.model_validate({
        key: case[key] for key in ("fen_before", "move_uci", "before_lines", "after_lines", "threat")
    } | {"engine": "fixture", "depth_reached": 16}).to_pack()
    pack.history_uci = case.get("history_uci", [])
    return pack


def verified_case(case: dict):
    return verify_pack(pack_case(case))


def _motif_rows(fixtures):
    for case in fixtures:
        expected = set(case["expect"]["motif_ids"])
        optional = set(case["expect"].get("also_ok", []))
        fired = {item.motif_id for item in run_all(verified_case(case))}
        yield case, expected, optional, fired


def motif_report() -> bool:
    print("case id | expected motif_ids | fired motif_ids | status")
    rows = list(_motif_rows(cases()))
    passed = True
    for case, expected, also_ok, fired in rows:
        status = "MISS" if expected - fired else "EXTRA" if fired - expected - also_ok else "OK"
        passed &= status == "OK"
        print(f"{case['id']} | {', '.join(sorted(expected)) or '-'} | {', '.join(sorted(fired)) or '-'} | {status}")
    identifiers = (set(_DETECTORS) - {"mate_pattern"}) | set(EDGE_EXAMPLES) | {shape[0] for shape in SHAPES}
    for _, expected, optional, fired in rows:
        identifiers.update(expected | optional | fired)
    print("\nmotif id | expected cases | true positive | missed | extra | optional fires | status")
    for motif_id in sorted(identifiers):
        expected_count = sum(motif_id in expected for _, expected, _, _ in rows)
        true_positive = sum(motif_id in expected and motif_id in fired for _, expected, _, fired in rows)
        missed = expected_count - true_positive
        extra = sum(motif_id in fired and motif_id not in expected | optional for _, expected, optional, fired in rows)
        optional_fires = sum(motif_id in fired and motif_id in optional and motif_id not in expected for _, expected, optional, fired in rows)
        status = "FAIL" if missed or extra else "PASS" if expected_count else "NOT COVERED"
        print(f"{motif_id} | {expected_count} | {true_positive} | {missed} | {extra} | {optional_fires} | {status}")
    return passed


def case_report() -> None:
    print("id | played move (SAN) | classification_expected | expect.story_type | expect.motif_ids")
    for case in cases():
        board = chess.Board(case["fen_before"])
        san = board.san(chess.Move.from_uci(case["move_uci"]))
        expected = case["expect"]
        print(f"{case['id']} | {san} | {case['classification_expected']} | {expected['story_type']} | {', '.join(expected['motif_ids']) or '-'}")


def story_report() -> bool:
    print("case id | expected story | actual story | selected findings | status | details")
    passed = 0
    fixtures = cases()
    for case, expected_motifs, optional, fired in _motif_rows(fixtures):
        story = build_story(verified_case(case), case["classification_expected"])
        expected = case["expect"]
        selected = {finding_id(item) for item in [story.main, *story.support]} - {None}
        draft = compose_from_story(story)
        text = " ".join(draft.values()).casefold()
        errors = []
        if story.type != expected["story_type"]:
            errors.append("story type")
        if expected_motifs and finding_id(story.main) not in expected_motifs:
            errors.append("main motif")
        if expected_motifs - fired or fired - expected_motifs - optional:
            errors.append("motifs")
        if expected.get("named_line") and (story.named_line != expected["named_line"] or expected["named_line"].casefold() not in text):
            errors.append("opening line name")
        if set(expected.get("support_motif_ids", [])) - {finding_id(item) for item in story.support}:
            errors.append("support motifs")
        if set(expected.get("effect_ids", [])) - selected:
            errors.append("effects")
        if any(square not in text for square in expected["must_mention_squares"]):
            errors.append("missing square")
        if any(re.search(r"\b" + re.escape(term.casefold()) + r"\b", text) for term in expected["must_not_mention"]):
            errors.append("forbidden term")
        valid, reason = guard_verdict(draft, story, check_copy=False)
        if not valid:
            errors.append(reason)
        passed += not errors
        print(f"{case['id']} | {expected['story_type']} | {story.type} | {', '.join(sorted(selected)) or '-'} | {'FAIL' if errors else 'PASS'} | {', '.join(errors) or '-'}")
    print(f"Golden stories: {passed}/{len(fixtures)} passed (classifications recomputed).")
    for identifier in REAL_CASES:
        if not any(case["id"] == identifier for case in real_cases()):
            print(f"{identifier} | SKIPPED | exported verified_pack missing")
    for case in real_cases():
        story = build_story(verified_case(case))
        print(f"{case['id']} | {story.classification} | {story.ep_loss:.4f} EP | {story.type} | {finding_id(story.main)}")
    return passed == len(fixtures)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--motifs", action="store_true")
    parser.add_argument("--cases", action="store_true")
    options = parser.parse_args()
    if options.motifs:
        sys.exit(0 if motif_report() else 1)
    elif options.cases:
        case_report()
    else:
        stories_ok = story_report()
        print()
        motifs_ok = motif_report()
        sys.exit(0 if stories_ok and motifs_ok else 1)


if __name__ == "__main__":
    main()
