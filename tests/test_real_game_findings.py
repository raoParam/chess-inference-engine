"""Regression checks for the reported game, including optional exact debug exports."""
from dataclasses import replace
from unittest.mock import patch
import urllib.error

import chess
import pytest

from backend.evidence.debug import build_debug
from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id
from backend.evidence.motifs.registry import run_all
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack
from backend.explanation.compose import compose_from_story, explain_story
from backend.explanation.guard import guard_verdict
from backend.explanation import llm_generator as llm
from scripts.golden_report import cases, real_cases, verified_case


def exd4_example():
    # Legal moves from the reported game, with deliberately synthetic engine scores.
    root = chess.Board()
    history = []
    for san in "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6 Nc3 Nb4 O-O c6 d4".split():
        move = root.parse_san(san)
        history.append(move.uci())
        root.push(move)
    move = root.parse_san("exd4")
    after = root.copy()
    after.push(move)
    replies = []
    for san in "Bxd5+ cxd5 Re1+ Kd6 Nb5+".split():
        response = after.parse_san(san)
        replies.append(response.uci())
        after.push(response)
    return EvidencePack(root.fen(), move.uci(), "synthetic regression", 16,
                        [Line(150, None, 16, [root.parse_san("Qf6").uci()])],
                        [Line(270, None, 16, replies)], history_uci=history)


def test_depth_basis_and_book_threshold():
    pack = exd4_example()
    pack.before_lines.append(Line(160, None, 16, [pack.move_uci, *pack.after_lines[0].pv]))
    deep = verify_pack(pack)
    assert deep.eval_basis == "after_lines[0]"
    story = build_story(deep, opening_book_hit=True, opening_name="Fried Liver Attack")
    assert .05 <= story.ep_loss < .10
    assert story.classification == "INACCURACY"
    assert "Fried Liver Attack" in compose_from_story(story)["because"]
    shallow = verify_pack(replace(pack, after_lines=[replace(pack.after_lines[0], depth=13)]))
    assert shallow.eval_basis == "before_lines[1]"
    assert build_story(shallow, opening_book_hit=True).classification == "BOOK"
    assert build_story(shallow).ep_loss < .05


def test_exd4_replay_opens_efile_and_hunts_king():
    verified = verify_pack(exd4_example())
    story = build_story(verified)
    output = compose_from_story(story)
    assert story.type == "STATIC"
    assert finding_id(story.main) == "opens_line_to_own_king"
    assert any(finding_id(item) == "king_hunt" for item in story.support)
    assert "Re1+" in output["because"] and "e-file" in output["because"]
    assert "Qf6" in output["because"] and "shielding the king" in output["because"]
    assert guard_verdict(output, story, check_copy=False)[0]
    unsupported = dict(output, because=output["because"] + " The king is forced to d6.")
    assert guard_verdict(unsupported, story, check_copy=False) == (False, "unsupported forced move")
    assert "eval_conflict" in verified.warnings


def test_fried_liver_compensation_and_beneficiary():
    fixture = next(case for case in cases() if case["id"] == "fried_liver_allowed")
    verified = verified_case(fixture)
    assert verified.compensation.get("played") == "white"
    assert "compensation" in verified.notes
    assert "eval_conflict" not in verified.warnings
    trace = build_debug(verified)
    story = build_story(verified, trace=trace)
    assert story.type == "TACTICAL"
    assert finding_id(story.main) in {"forcing_attack", "sacrificial_fork"}
    assert story.main.side == "opponent" and story.main.impact.ep_swing < 0
    assert story.named_line == "Fried Liver Attack"
    assert not any(item.motif_id in {"hanging_piece", "bad_exchange"} and item.side == "opponent" for item in run_all(verified))
    text = compose_from_story(story)["because"]
    assert all(word in text for word in ("e6", "castling", "Na5", "c4 bishop"))
    # An inaccuracy-sized engine loss must still route to the opponent’s attack.
    shallow_loss = verify_pack(replace(verified.pack, after_lines=[replace(verified.pack.after_lines[0], cp=120)]))
    inaccuracy = build_story(shallow_loss)
    assert inaccuracy.classification == "INACCURACY"
    assert inaccuracy.ep_loss < .10
    assert finding_id(inaccuracy.main) in {"forcing_attack", "sacrificial_fork"}


def test_provider_attempts_continue_after_exception_and_cooldown():
    llm._GROQ_COOLDOWN_UNTIL.clear()
    llm._KEY_COOLDOWN_UNTIL.clear()
    llm._GROQ_COOLDOWN_UNTIL[("test-groq", "second")] = llm.time.time() + 60
    error = urllib.error.URLError("test-groq failed")
    with patch.multiple(llm, GROQ_API_KEY="test-groq", GROQ_MODELS=["first", "second"],
                        GEMINI_API_KEY_1="test-gemini", GEMINI_API_KEY_2=""), \
            patch("urllib.request.urlopen", side_effect=error):
        assert llm.get_explanation("prompt") is None
    attempts = llm.LAST_ATTEMPTS.get()
    assert [item["error_class"] for item in attempts] == ["URLError", "Cooldown", "URLError", "MissingKey"]
    assert all({"provider", "model", "http_status", "error_class", "retry_after", "elapsed_ms", "prompt_chars", "message"} <= item.keys() for item in attempts)
    assert "test-groq" not in str(attempts)


def test_provider_chain_continues_after_guard_rejection():
    story = build_story(verify_pack(exd4_example()))
    good = {"headline": "The king loses cover",
            "because": "exd4 opens the e-file. Bxd5+ cxd5 Re1+ Kd6 Nb5+ chases the king. Qf6 keeps the e5 pawn protecting the king.",
            "line": "exd4 Bxd5+ cxd5 Re1+ Kd6 Nb5+", "lesson": "Check opposing sliders before opening files."}
    assert guard_verdict(good, story)[0]
    import json
    trace = {}
    with patch.multiple(llm, GROQ_API_KEY="test-groq", GROQ_MODELS=["first", "second"],
                        GEMINI_API_KEY_1="", GEMINI_API_KEY_2=""), \
            patch.object(llm, "call_groq", side_effect=["invalid JSON", json.dumps(good)]):
        result, source = explain_story(story, trace=trace)
    assert source == "llm" and result == good
    assert [attempt["guard"]["passed"] for attempt in trace["llm_attempts"]] == [False, True]


@pytest.mark.parametrize("identifier", ["nxd5_fried_liver", "exd4_open_efile"])
def test_exact_real_pack(identifier):
    case = next((case for case in real_cases() if case["id"] == identifier), None)
    if case is None:
        pytest.skip(f"Awaiting exported verified_pack: tests/golden/real/{identifier}.json")
    verified = verified_case(case)
    story = build_story(verified)
    draft = compose_from_story(story)
    expected = "INACCURACY" if story.ep_loss < .10 else "MISTAKE" if story.ep_loss < .20 else "BLUNDER"
    assert story.classification == expected
    assert story.ep_loss >= .05
    assert guard_verdict(draft, story, check_copy=False)[0]
    if identifier == "nxd5_fried_liver":
        assert story.type == "TACTICAL"
        assert finding_id(story.main) in {"forcing_attack", "sacrificial_fork"}
        assert story.named_line == "Fried Liver Attack"
        assert "compensation" in story.notes and "eval_conflict" not in verified.warnings
        assert any(finding_id(item) == "exposed_king" for item in story.support)
        assert all(token in draft["because"] for token in ("e6", "castling", "Na5", "c4 bishop"))
    else:
        assert story.type == "STATIC"
        assert finding_id(story.main) == "opens_line_to_own_king"
        assert any(finding_id(item) == "king_hunt" for item in story.support)
        assert all(token in draft["because"] for token in ("e-file", "Re1+", "Qf6"))
