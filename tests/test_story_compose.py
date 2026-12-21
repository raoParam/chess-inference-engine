import json

import pytest

from backend.evidence.judge import build_story
from backend.explanation.compose import _cache, compose_from_story, explain_story
from backend.explanation.guard import guard
from scripts.golden_report import cases, verified_case


@pytest.mark.parametrize("variant", ["good", "wrong_square", "banned", "bad_json", "wrong_piece", "wrong_number", "missing_guard", "wrong_owner"])
def test_guard_and_fallback(variant):
    _cache.clear()
    case = next(case for case in cases() if case["id"] == "queen_hangs")
    story = build_story(verified_case(case), "BLUNDER")
    answer = {"headline": "White loses the queen", "because": "The knight on c6 guards e5. White's capture gives up the queen for a pawn.",
              "line": "Qxe5+ Nxe5", "lesson": "Check the opponent's captures."}
    if variant == "wrong_square":
        answer["because"] += " The queen is on a8."
    elif variant == "banned":
        answer["because"] += " The engine says so."
    elif variant == "wrong_piece":
        answer["because"] += " The bishop helps."
    elif variant == "wrong_number":
        answer["because"] += " This costs 12 points."
    elif variant == "missing_guard":
        answer["because"] = "The knight captures the queen on e5."
    elif variant == "wrong_owner":
        answer["headline"] = "White can win Black's queen"
    output = "}{broken JSON" if variant == "bad_json" else json.dumps(answer)
    calls = []

    def fake(prompt, **kwargs):
        calls.append(prompt)
        return output

    result, source = explain_story(story, provider=fake)
    assert len(calls) == (2 if variant in {"banned", "bad_json"} else 1)
    assert guard(output, story) == (variant == "good")
    if variant == "good":
        assert result == answer and source == "llm"
        assert explain_story(story, provider=fake) == (answer, "llm")
        assert len(calls) == 1
    else:
        assert result == compose_from_story(story) and source == "template"


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_golden_fallback_is_guarded(case):
    story = build_story(verified_case(case), case["classification_expected"])
    result = compose_from_story(story)
    assert guard(result, story, check_copy=False)


def test_only_move_defence_guard_requires_verified_escape():
    from backend.explanation.guard import guard_verdict
    case = next(case for case in cases() if case["id"] == "only_move_defence")
    story = build_story(verified_case(case), "BLUNDER")
    answer = compose_from_story(story)
    answer["because"] = "Kf8 allows Rxf7#."
    assert guard_verdict(answer, story) == (False, "missing verified only defence")


def test_voice_repair_and_fenced_json():
    from backend.explanation.guard import guard_verdict
    case = next(case for case in cases() if case["id"] == "queen_hangs")
    story = build_story(verified_case(case), "BLUNDER")
    copied = compose_from_story(story)
    copied["because"] = " ".join(story.main.works_because[:2])
    assert guard_verdict(copied, story) == (False, "copied fact sentences")
    repaired = dict(copied, because="The knight on c6 guards e5. Taking the pawn costs White the queen.")
    answers = iter([json.dumps(copied), "Here is the answer:\n```json\n" + json.dumps(repaired) + "\n```"])
    prompts = []
    def provider(prompt, **kwargs):
        prompts.append(prompt)
        return next(answers)
    assert explain_story(story, provider=provider, observe=lambda *args: None) == (repaired, "llm")
    assert len(prompts) == 2
    assert "Rewrite in your own words" in prompts[1]


def test_banned_and_bad_square_never_retried():
    case = next(case for case in cases() if case["id"] == "queen_hangs")
    story = build_story(verified_case(case), "BLUNDER")
    answer = dict(compose_from_story(story), because="The knight on c6 guards e5. The swap on a8 wins the queen.")
    calls = []
    def fake(prompt, **kwargs):
        calls.append(prompt)
        return answer
    assert explain_story(story, provider=fake, observe=lambda *args: None)[1] == "template"
    assert len(calls) == 1


def test_golden_facts_avoid_banned_vocabulary():
    from backend.evidence.motifs.registry import run_all
    from backend.explanation.guard import BANNED
    for case in cases():
        for item in run_all(verified_case(case)):
            assert not any(BANNED.search(fact) for fact in [item.fact, *item.works_because])


def test_mate_guard_rejects_wrong_winner_and_blockers():
    from backend.explanation.guard import guard_verdict
    case = next(case for case in cases() if case["id"] == "scholar_mate_allowed")
    story = build_story(verified_case(case), "BLUNDER")
    answer = dict(compose_from_story(story), headline="Black mates with Qxf7#")
    assert guard_verdict(answer, story)[1] == "incorrect mating side"
    answer = dict(compose_from_story(story), because="All squares are blocked by its own pieces.")
    assert guard_verdict(answer, story)[1] == "incorrect claim that friendly pieces block every escape"
    answer = dict(compose_from_story(story), because="The pawn on e7 blocks the king.")
    assert guard_verdict(answer, story)[1] == "incorrect piece-square relation"
