import pytest
from dataclasses import replace
from backend.evidence.types import Line

from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id
from scripts.golden_report import cases, verified_case


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_golden_story(case):
    story = build_story(verified_case(case), case["classification_expected"])
    assert story.type == case["expect"]["story_type"]
    if case["expect"]["motif_ids"]:
        assert story.main.motif_id in case["expect"]["motif_ids"] + ["generic_mate"]
    if "effect_ids" in case["expect"]:
        assert set(case["expect"]["effect_ids"]) <= {finding_id(item) for item in [story.main, *story.support]}
    assert set(case["expect"].get("support_motif_ids", [])) <= {finding_id(item) for item in story.support}
    assert len(story.support) <= 2
    assert story.best_move_story is not None
    if case["id"] == "queen_hangs":
        assert all(item.motif_id != "bad_exchange" for item in [story.main, *story.support])


def test_positive_impact_uses_second_best():
    case = next(case for case in cases() if case["id"] == "royal_fork_played")
    verified = verified_case(case)
    verified.pack = replace(verified.pack, before_lines=[verified.pack.before_lines[0], Line(0, None, 16, ["d5b4"])])
    story = build_story(verified, "BEST")
    assert story.ep_loss == 0
    assert story.main.impact.ep_swing > .1


def test_small_loss_cannot_surface_negative_effect():
    from backend.evidence.types import MoveEffect
    case = next(case for case in cases() if case["id"] == "nc3_blocks_c_pawn")
    for grade in ("GOOD", "INACCURACY"):
        story = build_story(verified_case(case), grade)
        assert story.ep_loss < .05
        assert all(not isinstance(item, MoveEffect) or item.weight > 0 for item in [story.main, *story.support])
