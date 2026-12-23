"""Print golden explanations and optionally exercise the real provider chain."""

import argparse
import json
import logging
from pathlib import Path
import sys
from time import perf_counter, sleep
from statistics import quantiles
from unittest.mock import patch

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.golden_report import cases, real_cases, REAL_CASES, verified_case
from backend.evidence.judge import build_story
from backend.evidence.knowledge import finding_id
from backend.explanation.compose import explain_story
from backend.explanation.guard import failure_class
from backend.explanation.llm_generator import LAST_PROVIDER, get_explanation
from backend import config


def _safe_json(value, secrets: tuple[str, ...]) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
            escaped = json.dumps(secret, ensure_ascii=False)[1:-1]
            text = text.replace(escaped, "[REDACTED]")
    return text


def _position(line: dict) -> dict:
    return {"score_cp": line["cp"], "mate_in": line["mate"], "depth": line["depth"],
            "pv": line["pv"], "best_move_uci": line["pv"][0] if line["pv"] else ""}


def api_sample(case: dict, use_llm: bool, secrets: tuple[str, ...]) -> None:
    from fastapi.testclient import TestClient
    from backend.api.main import app

    board = chess.Board(case["fen_before"])
    move = chess.Move.from_uci(case["move_uci"])
    san, index, turn = board.san(move), board.ply(), "w" if board.turn else "b"
    board.push(move)
    before = _position(case["before_lines"][0])
    before["alt_lines"] = [_position(line) | {"multipv": i} for i, line in enumerate(case["before_lines"][1:], 2)]
    data = {"index": index, "turn": turn, "san": san, "uci": case["move_uci"],
            "fen_before": case["fen_before"], "fen_after": board.fen(), "eval_before": before,
            "eval_after": _position(case["after_lines"][0]), "threat": case["threat"]}
    pack = {key: case[key] for key in ("fen_before", "move_uci", "before_lines", "after_lines", "threat")}
    pack.update(engine="fixture", depth_reached=16)
    grade = case["classification_expected"]
    requests = [
        ("/analyze/evidence/explain", {"move_evidence": data, "classification_override": grade}),
        ("/analyze/explain", {"fen_before": case["fen_before"], "move": case["move_uci"],
                             "evidence_pack": pack, "classification_override": grade}),
    ]
    from contextlib import nullcontext
    provider = nullcontext() if use_llm else patch("backend.api.routes.analyze.get_explanation", return_value=None)
    with provider, TestClient(app) as client:
        for url, payload in requests:
            response = client.post(url, json=payload)
            response.raise_for_status()
            body = response.json()
            assert isinstance(body["explanation"], str) and isinstance(body["lesson"], str)
            print(f"{url} HTTP {response.status_code} {_safe_json(body, secrets)}", flush=True)
    print("explanation and lesson: plain text strings in both responses.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llm", action="store_true", help="Call the configured providers and record guard verdicts")
    parser.add_argument("--real", action="store_true", help="Run the two real-game packs only")
    parser.add_argument("--case", action="append", help="Run a particular case ID (repeatable)")
    options = parser.parse_args()
    fixtures = real_cases() if options.real else cases() + real_cases()
    if options.case:
        fixtures = [case for case in fixtures if case["id"] in options.case]
    if options.real and len(fixtures) != len(REAL_CASES):
        parser.error("Both tests/golden/real verified-pack files are required for --real")
    if not fixtures:
        parser.error("No matching fixtures")
    secrets = (config.GROQ_API_KEY, config.GEMINI_API_KEY_1, config.GEMINI_API_KEY_2)
    use_llm = options.llm and any(secrets)
    if options.llm:
        logging.getLogger("backend.explanation.llm_generator").setLevel(logging.WARNING)
        print("Live provider chain enabled." if use_llm else "No local provider key available. Fallback-only output.", flush=True)
    timings = []
    accepted = 0
    calls = 0
    def spaced_provider(prompt, **kwargs):
        nonlocal calls
        if calls:
            sleep(2)
        calls += 1
        return get_explanation(prompt, **kwargs)

    for case in fixtures:
        start = perf_counter()
        story = build_story(verified_case(case))
        explanation, _ = explain_story(story, use_llm=False)
        timings.append((perf_counter() - start) * 1000)
        print(f"{case['id']} | {story.type} | {finding_id(story.main) or '-'}", flush=True)
        if use_llm and story.type == "UNEXPLAINED":
            print("  guard: SKIPPED (deterministic UNEXPLAINED)")
            print("  provider: none")
            print("  retries: 0")
            print("  source: template")
        elif use_llm:
            attempts = []
            def observe(raw, passed, reason):
                attempts.append((LAST_PROVIDER.get(), passed, reason))
                print(f"  raw: {_safe_json(raw, secrets)}", flush=True)
                print(f"  guard: {'PASS' if passed else 'FAIL'} [{failure_class(reason)}] ({reason})", flush=True)
                print(f"  provider: {LAST_PROVIDER.get() or 'none'}", flush=True)
            trace = {}
            explanation, source = explain_story(story, observe=observe, provider=spaced_provider, trace=trace)
            for attempt in trace.get("llm_attempts", []):
                print(f"  attempt: {_safe_json(attempt, secrets)}", flush=True)
            print(f"  retries: {max(0, len(attempts)-1)}")
            print(f"  source: {source}")
            accepted += source == "llm"
        elif options.llm:
            print("  raw: null")
            print("  guard: SKIPPED (no local key)")
            print("  source: template")
            print("  provider: none")
            print("  retries: 0")
        for field, value in explanation.items():
            for secret in secrets:
                if secret:
                    value = value.replace(secret, "[REDACTED]")
            print(f"  {field}: {value}", flush=True)
    p95 = quantiles(timings, n=20, method="inclusive")[-1] if len(timings) > 1 else timings[0]
    print(f"p95 latency (no LLM): {p95:.2f} ms")
    if options.llm:
        print(f"Accepted: {accepted}; fallback: {len(timings)-accepted}")
        if not options.real and not options.case:
            api_sample(next(case for case in cases() if case["id"] == "queen_hangs"), use_llm, secrets)


if __name__ == "__main__":
    main()
