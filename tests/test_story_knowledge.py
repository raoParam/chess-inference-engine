from backend.evidence.knowledge import _read, examples_for, terms_for
from backend.evidence.judge import build_story
from backend.evidence.motifs.registry import _DETECTORS
from backend.evidence.motifs.mates import EDGE_EXAMPLES, SHAPES
from backend.evidence.static.finder import LABELS
from backend.evidence.static.effects import EFFECT_IDS
from scripts.golden_report import cases, verified_case


def test_draft_knowledge_covers_detectors_and_features():
    story = build_story(verified_case(cases()[0]))
    terms = _read("chess_terms.json")
    ids = {term["id"] for term in terms}
    assert (set(_DETECTORS) - {"mate_pattern"}) | set(EDGE_EXAMPLES) | {p for p, _, _ in SHAPES} | set(LABELS) <= ids
    assert len(ids) == len(terms)
    assert EFFECT_IDS <= ids
    assert all(term["review_status"] == "draft_needs_human_review" for term in terms)
    assert terms_for(story)[0]["id"] == "scholars_mate"


def test_examples_rank_by_motif_then_story():
    story = build_story(verified_case(cases()[0]))
    examples = _read("style_examples.json")
    assert 30 <= len(examples) <= 40
    assert {item["story"]["type"] for item in examples} == {"TACTICAL", "STATIC", "UNEXPLAINED", "NONE"}
    assert examples_for(story)[0]["story"]["motif_id"] == "scholars_mate"
    assert examples_for(story) == examples_for(story)


def test_lessons_are_distinct_and_specific():
    terms = _read("chess_terms.json")
    lessons = [term["lesson"] for term in terms]
    assert len(set(lessons)) == len(lessons)
    assert all("compare the strongest replies" not in lesson.lower() for lesson in lessons)
    assert all(len(lesson.split()) >= 5 for lesson in lessons)
