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
    answer = {"headline": "White hangs the queen", "because": "The knight on c6 guards e5. White's capture gives up the queen for a pawn. Better was Qf3 to protect the e4 pawn.",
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
    assert len(calls) == (2 if variant in {"banned", "bad_json", "missing_guard"} else 1)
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
    copied["because"] = " ".join(story.main.works_because[:2]) + " Better was Qf3 to protect the e4 pawn."
    assert guard_verdict(copied, story) == (False, "copied fact sentences")
    repaired = dict(copied, because="The knight on c6 guards e5. Taking the pawn costs White the queen. Better was Qf3 to protect the e4 pawn.")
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


def _golden_story(identifier):
    case = next(case for case in cases() if case["id"] == identifier)
    return build_story(verified_case(case), case["classification_expected"])


def test_verified_effect_is_plain_and_hedged_effect_is_voice_failure():
    from backend.explanation.guard import failure_class, guard_verdict
    story = _golden_story("nf3_attacks_e5")
    answer = compose_from_story(story)
    assert "develops the knight" in answer["because"]
    assert "g1 to f3" not in answer["because"]
    assert guard(answer, story, check_copy=False)
    answer["because"] = "Nf3 usually develops the knight."
    assert failure_class(guard_verdict(answer, story)[1]) == "VOICE"
    assert "castles" in compose_from_story(_golden_story("castle_kingside"))["because"]
    castle = _golden_story("castle_kingside")
    answer = dict(compose_from_story(castle), because="O-O castles. The king moves to g1.")
    assert failure_class(guard_verdict(answer, castle)[1]) == "VOICE"


def test_named_term_and_defender_omission_get_one_explicit_repair():
    from backend.explanation.guard import failure_class, guard_verdict
    story = _golden_story("queen_hangs")
    good = dict(compose_from_story(story), because="The knight on c6 protects e5. White gives up the queen for a pawn. Better was Qf3 to protect the e4 pawn.")
    missing = dict(good, headline="White loses the queen", because="The knight captures the queen.")
    assert failure_class(guard_verdict(missing, story)[1]) == "OMISSION"
    prompts = []
    def provider(prompt, **kwargs):
        prompts.append(prompt)
        return missing if len(prompts) == 1 else good
    assert explain_story(story, provider=provider, observe=lambda *args: None) == (good, "llm")
    assert len(prompts) == 2
    assert "You left out:" in prompts[1] and "Hanging piece" in prompts[1] and "guards e5" in prompts[1]


@pytest.mark.parametrize("extra", ["Qe5", "a2a4", "White plays Nxe5", "The queen on c6 guards e5"])
def test_hallucinations_never_retried(extra):
    from backend.explanation.guard import failure_class, guard_verdict
    story = _golden_story("queen_hangs")
    answer = dict(compose_from_story(story), because="The knight on c6 guards e5. " + extra + ".")
    assert failure_class(guard_verdict(answer, story)[1]) == "HALLUCINATION"
    calls = []
    def provider(prompt, **kwargs):
        calls.append(prompt)
        return answer
    assert explain_story(story, provider=provider, observe=lambda *args: None)[1] == "template"
    assert len(calls) == 1


def test_unexplained_san_conversion_and_no_causal_claims():
    from backend.explanation.guard import failure_class, guard_verdict
    from backend.explanation.story_prompt import build_story_prompt
    story = _golden_story("unexplained_swing")
    answer = compose_from_story(story)
    assert story.played_san == "a3" and story.preferred_san == "h3"
    assert "a2a3" not in build_story_prompt(story)
    def forbidden_provider(*args, **kwargs):
        pytest.fail("UNEXPLAINED must never call the provider")
    assert explain_story(story, provider=forbidden_provider, observe=lambda *a: None) == (answer, "template")
    for claim in ["a3 weakens the position. A deeper line may explain it.", "a3 loses time. The reason may be a few moves deep.", "Bd3 is preferred. The reason may be a few moves deep."]:
        assert failure_class(guard_verdict(dict(answer, because=claim), story)[1]) == "HALLUCINATION"


def test_mate_escape_reasons_and_static_comparison_required():
    from backend.explanation.guard import failure_class, guard_verdict
    mate = _golden_story("back_rank_played")
    answer = dict(compose_from_story(mate), because="Back-rank mate. The king has no escape.")
    assert failure_class(guard_verdict(answer, mate)[1]) == "OMISSION"
    assert "f7" in guard_verdict(answer, mate)[1]
    static = _golden_story("ke2_loses_castling")
    answer = dict(compose_from_story(static), because="Nf3 is preferred to Ke2.")
    assert failure_class(guard_verdict(answer, static)[1]) == "OMISSION"


def test_mate_escape_claim_cannot_assign_two_blocked_squares_to_one_pawn():
    from backend.explanation.guard import failure_class, guard_verdict
    story = _golden_story("smothered_played")
    answer = dict(compose_from_story(story), because="Smothered mate. Its pawn blocks g7 and h7. Its rook blocks g8.")
    assert failure_class(guard_verdict(answer, story)[1]) == "HALLUCINATION"
    assert guard(dict(answer, because="Smothered mate. Its pawns block g7 and h7. Its rook blocks g8."), story)


def test_composer_v2_structure_and_prior_square():
    for case in cases():
        story = build_story(verified_case(case), case["classification_expected"])
        result = compose_from_story(story)
        assert result["headline"].casefold() not in result["because"].casefold()
        if story.classification in {"INACCURACY", "MISTAKE", "BLUNDER", "MISS"} and story.preferred_san != story.played_san and story.type != "UNEXPLAINED" and story.best_move_story.main is not None:
            assert f"Better was {story.preferred_san}" in result["because"]
    scholar = _golden_story("scholar_mate_allowed")
    result = compose_from_story(scholar)
    assert "f7 was attacked" in result["because"] and "defended only by the king" in result["because"]
    assert result["because"].startswith("After Nf6, Qxf7# is Scholar’s mate.")
    assert compose_from_story(_golden_story("smothered_played"))["because"].startswith("Nf7# is smothered mate.")
