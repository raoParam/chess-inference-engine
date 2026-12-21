"""Offline puzzle validation contract tests using small legal CSV fixtures."""

import csv
import json
import shutil
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import chess
import pytest

from scripts.puzzle_theme_check import (
    Puzzle, ThemeMetrics, evaluate_puzzle, from_puzzle, main, resolve_input,
    sample_puzzles, write_report,
)


FORK = Puzzle(
    "fork01", "4k3/8/1q6/3N4/8/8/8/4K3 b - - 0 1",
    ("b6a6", "d5c7", "e8d7", "c7a6"),
    frozenset({"fork", "short"}),
)
QUIET = Puzzle(
    "quiet01", chess.STARTING_FEN, ("e2e4", "e7e5", "g1f3"),
    frozenset({"middlegame"}),
)


@pytest.fixture
def temporary_path():
    # Each test owns its directory inside the writable workspace.
    parent = Path(__file__).resolve().parent
    directory = parent / f".puzzle-test-{uuid4().hex}"
    directory.mkdir()
    try:
        yield directory
    finally:
        assert directory.resolve().parent == parent
        shutil.rmtree(directory)


def write_csv(path, puzzles):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["PuzzleId", "FEN", "Moves", "Themes"])
        writer.writeheader()
        for puzzle in puzzles:
            writer.writerow({
                "PuzzleId": puzzle.puzzle_id, "FEN": puzzle.fen,
                "Moves": " ".join(puzzle.moves), "Themes": " ".join(sorted(puzzle.themes)),
            })


def test_input_explicit_then_environment_then_defaults(temporary_path, monkeypatch):
    tmp_path = temporary_path
    data = tmp_path / "data"
    data.mkdir()
    fallback = data / "lichess_db_puzzle.csv.zst"
    fallback.touch()
    env_input = tmp_path / "environment.csv"
    explicit = tmp_path / "explicit.csv"
    env_input.touch()
    explicit.touch()
    monkeypatch.setenv("PUZZLE_CSV", str(env_input))
    assert resolve_input(explicit, tmp_path) == explicit
    assert resolve_input(None, tmp_path) == env_input
    monkeypatch.delenv("PUZZLE_CSV")
    assert resolve_input(None, tmp_path) == fallback
    plain = data / "lichess_db_puzzle.csv"
    plain.touch()
    assert resolve_input(None, tmp_path) == plain
    with pytest.raises(FileNotFoundError, match="missing"):
        resolve_input(tmp_path / "absent.csv", tmp_path)


def test_seeded_reservoir_sample_reproducible_and_unmapped_themes_retained(temporary_path):
    tmp_path = temporary_path
    path = tmp_path / "puzzles.csv"
    puzzles = [replace(FORK, puzzle_id=f"fork{i}") for i in range(10)] + [QUIET]
    write_csv(path, puzzles)
    first, total, themes = sample_puzzles(path, 4, 1)
    second, _, _ = sample_puzzles(path, 4, 1)
    assert first == second and total == 11 and len(first) == 4
    assert len({puzzle.puzzle_id for puzzle in first}) == 4
    assert themes == {"fork", "short", "middlegame"}


def test_pack_applies_opponent_move_and_normalizes_white_pov():
    pack = from_puzzle(FORK)
    board = chess.Board(FORK.fen)
    board.push_uci(FORK.moves[0])
    assert pack.fen_before == board.fen()
    assert pack.move_uci == "d5c7"
    assert pack.before_lines[0].pv == list(FORK.moves[1:])
    assert pack.after_lines[0].pv == list(FORK.moves[2:])
    assert pack.before_lines[0].cp == 500
    assert from_puzzle(QUIET).before_lines[0].cp == -500
    mate = Puzzle("mate", chess.STARTING_FEN, ("f2f3", "e7e5", "g2g4", "d8h4"),
                  frozenset({"mateIn2"}))
    mate_pack = from_puzzle(mate)
    assert mate_pack.before_lines[0].mate == -2
    assert mate_pack.before_lines[0].cp is None


def test_puzzle_runs_verified_played_line_only():
    result = evaluate_puzzle(FORK)
    assert "fork" in result.fired
    assert result.evidence
    assert all(finding["line"] == "played" for finding in result.evidence)
    assert result.peak_bytes > 0


def test_precision_recall_examples_and_reviewed_report(temporary_path):
    tmp_path = temporary_path
    metric = ThemeMetrics("fork", ["fork"])
    positive = evaluate_puzzle(FORK)
    metric.record(positive)
    metric.record(replace(positive, puzzle=replace(FORK, puzzle_id="untagged", themes=frozenset())))
    metric.record(evaluate_puzzle(replace(QUIET, themes=frozenset({"fork"}))))
    for index in range(6):
        metric.record(replace(positive, puzzle=replace(FORK, puzzle_id=f"extra{index}", themes=frozenset())))
    summary = metric.summary()
    assert summary["tagged"] == 2 and summary["true_positive"] == 1
    assert summary["recall"] == 0.5 and summary["precision"] == 1 / 8
    assert len(metric.false_positive_examples) == 5 and len(metric.false_negative_examples) == 1
    metadata = {
        "input": "fixture", "sample": 9, "dataset_rows": 9, "seed": 1,
        "sample_hash": "fixture", "runtime_seconds": .1,
        "peak_mib": 10, "workers": 1, "unmapped_themes": ["short"],
    }
    path = tmp_path / "puzzle_check.md"
    write_report(path, metadata, [metric], verdicts={
        "fork:false_positive:untagged": {"verdict": "missing tag", "reason": "Verified knight fork in fixture."},
    })
    assert "missing tag" in path.read_text(encoding="utf-8")
    actual = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert actual["metrics"][0] == summary
    assert actual["examples"]["fork"]["false_positive"][0]["verdict"] == "missing tag"
    write_report(path, metadata, [metric], baseline=actual)
    assert "## Before / after" in path.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="different puzzle sample"):
        write_report(path, {**metadata, "sample_hash": "different"}, [metric], baseline=actual)


def test_compressed_csv_stream_is_equivalent_when_dev_dependency_installed(temporary_path):
    tmp_path = temporary_path
    zstandard = pytest.importorskip("zstandard")
    plain = tmp_path / "puzzles.csv"
    compressed = tmp_path / "puzzles.csv.zst"
    write_csv(plain, [FORK, QUIET])
    compressed.write_bytes(zstandard.ZstdCompressor().compress(plain.read_bytes()))
    assert sample_puzzles(plain, 2, 1) == sample_puzzles(compressed, 2, 1)


def test_cli_uses_explicit_input_and_writes_report(temporary_path, monkeypatch, capsys):
    input_path = temporary_path / "puzzles.csv"
    report_path = temporary_path / "puzzle_check.md"
    write_csv(input_path, [FORK, QUIET])
    monkeypatch.setattr("sys.argv", [
        "puzzle_theme_check.py", "--input", str(input_path),
        "--sample", "2", "--seed", "1", "--themes", "fork",
        "--report", str(report_path),
    ])
    assert main() == 0
    assert "fork | 1 | 100.0% | 1 | 100.0%" in capsys.readouterr().out
    report = json.loads(report_path.with_suffix(".json").read_text(encoding="utf-8"))
    assert report["metadata"]["sample"] == 2
    assert report["metrics"][0]["recall"] == 1
