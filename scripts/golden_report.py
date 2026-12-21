"""Report legal golden fixtures and the motifs detected in each verified line."""

import argparse
import json
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.evidence.motifs.registry import run_all
from backend.evidence.pack import EvidencePackSchema
from backend.evidence.verify import verify_pack
from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id


def cases() -> list[dict]:
    return [json.loads(row) for row in (ROOT / "tests/golden/cases.jsonl").read_text(encoding="utf-8").splitlines() if row.strip()]


def verified_case(case: dict):
    return verify_pack(EvidencePackSchema.model_validate({
        key: case[key] for key in ("fen_before", "move_uci", "before_lines", "after_lines", "threat")
    } | {"engine": "fixture", "depth_reached": 16}).to_pack())


def motif_report() -> None:
    print("case id | expected motif_ids | fired motif_ids | status")
    for case in cases():
        expected = set(case["expect"]["motif_ids"])
        also_ok = set(case["expect"].get("also_ok", []))
        fired = {item.motif_id for item in run_all(verified_case(case))}
        status = "MISS" if expected - fired else "EXTRA" if fired - expected - also_ok else "OK"
        print(f"{case['id']} | {', '.join(sorted(expected)) or '-'} | {', '.join(sorted(fired)) or '-'} | {status}")


def case_report() -> None:
    print("id | played move (SAN) | classification_expected | expect.story_type | expect.motif_ids")
    for case in cases():
        board = chess.Board(case["fen_before"])
        san = board.san(chess.Move.from_uci(case["move_uci"]))
        expected = case["expect"]
        print(f"{case['id']} | {san} | {case['classification_expected']} | {expected['story_type']} | {', '.join(expected['motif_ids']) or '-'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--motifs", action="store_true")
    parser.add_argument("--cases", action="store_true")
    options = parser.parse_args()
    if options.motifs:
        motif_report()
    elif options.cases:
        case_report()
    else:
        print("case id | expected story | actual story | expected effects | selected findings | status")
        for case in cases():
            story = build_story(verified_case(case), case["classification_expected"])
            expected = case["expect"]["story_type"]
            effect_ids = set(case["expect"].get("effect_ids", []))
            selected = {finding_id(item) for item in [story.main, *story.support]} - {None}
            status = "OK" if expected == story.type and effect_ids <= selected else "FAIL"
            print(f"{case['id']} | {expected} | {story.type} | {', '.join(sorted(effect_ids)) or '-'} | {', '.join(sorted(selected)) or '-'} | {status}")


if __name__ == "__main__":
    main()
