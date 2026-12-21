"""Offline, reproducible comparison of verified motifs with Lichess puzzle tags."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import random
import re
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TextIO

import chess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.evidence.ledger import build_ledger
from backend.evidence.motifs.registry import run_all
from backend.evidence.timeline import replay
from backend.evidence.types import EvidencePack, Line
from backend.evidence.verify import verify_pack

THEME_MAP: dict[str, frozenset[str]] = {
    "fork": frozenset({"fork"}),
    "pin": frozenset({"pin"}),
    "skewer": frozenset({"skewer"}),
    "discoveredAttack": frozenset({"discovered_attack", "discovered_check"}),
    "doubleCheck": frozenset({"double_check"}),
    "hangingPiece": frozenset({"hanging_piece"}),
    "trappedPiece": frozenset({"trapped_piece"}),
    "deflection": frozenset({"deflection_decoy"}),
    "attraction": frozenset({"deflection_decoy"}),
    "capturingDefender": frozenset({"removal_of_defender"}),
    "xRayAttack": frozenset({"x_ray"}),
    "intermezzo": frozenset({"zwischenzug"}),
    "sacrifice": frozenset({"sacrifice"}),
    "promotion": frozenset({"promotion_threat"}),
}


@dataclass(frozen=True)
class Puzzle:
    puzzle_id: str
    fen: str
    moves: tuple[str, ...]
    themes: frozenset[str]


@dataclass
class PuzzleResult:
    puzzle: Puzzle
    fired: frozenset[str]
    evidence: list[dict]
    warnings: list[str]
    worker_pid: int
    peak_bytes: int


@dataclass
class ThemeMetrics:
    theme: str
    detectors: list[str]
    tagged: int = 0
    fires: int = 0
    true_positive: int = 0
    false_positive_examples: list[dict] = field(default_factory=list)
    false_negative_examples: list[dict] = field(default_factory=list)

    def record(self, result: PuzzleResult):
        tagged = self.theme in result.puzzle.themes
        fired = any(detector in result.fired for detector in self.detectors)
        self.tagged += int(tagged)
        self.fires += int(fired)
        self.true_positive += int(tagged and fired)
        if fired and not tagged and len(self.false_positive_examples) < 5:
            self.false_positive_examples.append(example(result))
        if tagged and not fired and len(self.false_negative_examples) < 5:
            self.false_negative_examples.append(example(result))

    def summary(self) -> dict:
        return {
            "theme": self.theme,
            "detectors": self.detectors,
            "tagged": self.tagged,
            "fires": self.fires,
            "true_positive": self.true_positive,
            "recall": self.true_positive / self.tagged if self.tagged else None,
            "precision": self.true_positive / self.fires if self.fires else None,
        }


def resolve_input(explicit: str | Path | None, root: Path = ROOT) -> Path:
    selected = explicit or os.environ.get("PUZZLE_CSV")
    if selected:
        candidates = [Path(selected).expanduser()]
    else:
        candidates = [root / "data/lichess_db_puzzle.csv", root / "data/lichess_db_puzzle.csv.zst"]
    for path in candidates:
        if path.is_file():
            return path.resolve()
    expected = " or ".join(str(path.absolute()) for path in candidates)
    raise FileNotFoundError(f"Puzzle dataset is missing. Expected {expected}")


@contextmanager
def csv_stream(path: Path) -> Iterator[TextIO]:
    if path.suffix.lower() == ".zst":
        try:
            import zstandard
        except ImportError as exc:
            raise RuntimeError("Compressed input requires the dev-only dependency: pip install -r requirements-dev.txt") from exc
        with path.open("rb") as source:
            with zstandard.ZstdDecompressor().stream_reader(source) as reader:
                with io.TextIOWrapper(reader, encoding="utf-8-sig", newline="") as text:
                    yield text
    else:
        with path.open(encoding="utf-8-sig", newline="") as text:
            yield text


def sample_puzzles(path: Path, size: int, seed: int) -> tuple[list[Puzzle], int, set[str]]:
    """Uniform reservoir sample without decompressing the dataset to disk."""
    if size < 1:
        raise ValueError("Sample size must be positive")
    rng = random.Random(seed)
    sample: list[Puzzle] = []
    all_themes: set[str] = set()
    total = 0
    with csv_stream(path) as stream:
        reader = csv.DictReader(stream)
        required = {"PuzzleId", "FEN", "Moves", "Themes"}
        if not reader.fieldnames or not required <= set(reader.fieldnames):
            raise ValueError(f"CSV must contain columns: {', '.join(sorted(required))}")
        for total, row in enumerate(reader, 1):
            themes = frozenset(row["Themes"].split())
            all_themes.update(themes)
            index = total - 1 if total <= size else rng.randrange(total)
            if index < size:
                puzzle = Puzzle(row["PuzzleId"], row["FEN"], tuple(row["Moves"].split()), themes)
                if total <= size:
                    sample.append(puzzle)
                else:
                    sample[index] = puzzle
    return sample, total, all_themes


def from_puzzle(puzzle: Puzzle) -> EvidencePack:
    """Play the opponent's setup move before constructing the solver's evidence."""
    if len(puzzle.moves) < 2:
        raise ValueError(f"{puzzle.puzzle_id}: puzzle has no solver move")
    board = chess.Board(puzzle.fen)
    if not board.is_valid():
        raise ValueError(f"{puzzle.puzzle_id}: invalid puzzle FEN")
    board.push_uci(puzzle.moves[0])
    solver = 1 if board.turn == chess.WHITE else -1
    distance = next((int(match.group(1)) for theme in sorted(puzzle.themes)
                     if (match := re.fullmatch(r"mateIn([1-9][0-9]*)", theme))), None)
    return EvidencePack(
        fen_before=board.fen(), move_uci=puzzle.moves[1], engine="lichess_puzzle_fixture",
        depth_reached=20,
        before_lines=[Line(500 * solver if distance is None else None,
                           distance * solver if distance is not None else None,
                           20, list(puzzle.moves[1:13]))],
        after_lines=[Line(None, None, 20, list(puzzle.moves[2:14]))],
    )


def peak_memory_bytes() -> int:
    """Peak resident memory for the current process on Windows or POSIX."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        get_process = ctypes.windll.kernel32.GetCurrentProcess
        get_process.restype = wintypes.HANDLE
        get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_memory.restype = wintypes.BOOL
        info = Counters()
        info.cb = ctypes.sizeof(info)
        return int(info.PeakWorkingSetSize) if get_memory(get_process(), ctypes.byref(info), info.cb) else 0
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def evaluate_puzzle(puzzle: Puzzle) -> PuzzleResult:
    verified = verify_pack(from_puzzle(puzzle))
    timeline = replay(verified.pack.fen_before, verified.played_line, max_plies=len(verified.played_line))
    ledgers = [build_ledger(chess.Board(verified.pack.fen_before))]
    ledgers.extend(build_ledger(chess.Board(ply.fen_after)) for ply in timeline.plies)
    findings = run_all(verified, {"played": timeline}, {"played": ledgers}, line_names={"played"})
    return PuzzleResult(
        puzzle, frozenset(finding.motif_id for finding in findings),
        [asdict(finding) for finding in findings], verified.warnings,
        os.getpid(), peak_memory_bytes(),
    )


def example(result: PuzzleResult) -> dict:
    return {
        "puzzle_id": result.puzzle.puzzle_id,
        "fen": result.puzzle.fen,
        "moves": list(result.puzzle.moves),
        "themes": sorted(result.puzzle.themes),
        "fired": sorted(result.fired),
        "warnings": result.warnings,
        "evidence": result.evidence,
    }


def evaluate_sample(
    sample: list[Puzzle], themes: list[str], workers: int = 1,
) -> tuple[list[ThemeMetrics], dict[int, int]]:
    metrics = [ThemeMetrics(theme, sorted(THEME_MAP[theme])) for theme in themes]
    peaks: dict[int, int] = {}
    pool = ProcessPoolExecutor(max_workers=workers) if workers > 1 else nullcontext()
    with pool as executor:
        results = executor.map(evaluate_puzzle, sample, chunksize=32) if executor else map(evaluate_puzzle, sample)
        for index, result in enumerate(results, 1):
            peaks[result.worker_pid] = max(peaks.get(result.worker_pid, 0), result.peak_bytes)
            for metric in metrics:
                metric.record(result)
            if index % 1000 == 0:
                print(f"Validated {index:,}/{len(sample):,} puzzles", flush=True)
    peaks[os.getpid()] = max(peaks.get(os.getpid(), 0), peak_memory_bytes())
    return metrics, peaks


def percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def write_report(
    path: Path, metadata: dict, metrics: list[ThemeMetrics],
    baseline: dict | None = None, verdicts: dict | None = None,
) -> None:
    summaries = [metric.summary() for metric in metrics]
    before = {row["theme"]: row for row in baseline["metrics"]} if baseline else {}
    if baseline and baseline["metadata"]["sample_hash"] != metadata["sample_hash"]:
        raise ValueError("The baseline uses a different puzzle sample")
    rows = [
        "# Puzzle theme validation", "",
        f"Input: `{metadata['input']}`", "",
        f"Sample: {metadata['sample']:,} of {metadata['dataset_rows']:,} puzzles; seed {metadata['seed']}.",
        f"Sample SHA-256: `{metadata['sample_hash']}`",
        f"Runtime: {metadata['runtime_seconds']:.2f} s.",
        f"Peak resident memory: {metadata['peak_mib']:.2f} MiB"
        + (" (sum of per-process peaks, an upper bound)." if metadata["workers"] > 1 else "."),
        "Precision is a lower bound because puzzle tags may omit verified tactics.",
        "Undefined metrics (no tagged puzzles or no fires) are shown as —.",
        "", "| Theme | Detector(s) | Tagged | Recall | Fires | Precision | Target |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for entry in summaries:
        target = "n < 200" if entry["tagged"] < 200 else (
            "PASS" if (entry["precision"] or 0) >= .85 and (entry["recall"] or 0) >= .5 else "REVIEW"
        )
        rows.append(f"| {entry['theme']} | {', '.join(entry['detectors'])} | {entry['tagged']} | "
                    f"{percent(entry['recall'])} | {entry['fires']} | {percent(entry['precision'])} | {target} |")
    if baseline:
        rows.extend(["", "## Before / after", "", "| Theme | Tagged | Recall before | Recall after | Fires before | Fires after | Precision before | Precision after |",
                     "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
        for entry in summaries:
            if entry["theme"] not in before:
                continue
            prior = before[entry["theme"]]
            rows.append(f"| {entry['theme']} | {entry['tagged']} | {percent(prior['recall'])} | {percent(entry['recall'])} | "
                        f"{prior['fires']} | {entry['fires']} | {percent(prior['precision'])} | {percent(entry['precision'])} |")
    rows.extend(["", "## Unmapped themes", "", ", ".join(metadata["unmapped_themes"]) or "None",
                 "", "## Disagreement examples", "",
                 "Verdicts must be independently reviewed; an unreviewed example remains pending."])
    for metric in metrics:
        rows.extend(["", f"### {metric.theme}"])
        for kind, examples in (("false_positive", metric.false_positive_examples),
                               ("false_negative", metric.false_negative_examples)):
            rows.extend(["", f"**{kind.replace('_', ' ').title()} ({len(examples)} recorded)**", ""])
            for item in examples:
                key = f"{metric.theme}:{kind}:{item['puzzle_id']}"
                review = (verdicts or {}).get(key, {})
                item["verdict"] = review.get("verdict", "pending independent review")
                item["reason"] = review.get("reason", "")
                rows.append(f"- **{item['puzzle_id']}** · {item['verdict']}"
                            + (f" · {item['reason']}" if item["reason"] else ""))
                rows.extend([f"  - FEN: `{item['fen']}`", f"  - Moves: `{' '.join(item['moves'])}`",
                             f"  - Themes: {', '.join(item['themes'])}",
                             f"  - Fired: {', '.join(item['fired']) or 'none'}"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({
        "metadata": metadata,
        "metrics": summaries,
        "examples": {metric.theme: {"false_positive": metric.false_positive_examples,
                                   "false_negative": metric.false_negative_examples} for metric in metrics},
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="CSV or CSV.zst; otherwise PUZZLE_CSV, then data/lichess_db_puzzle.csv[.zst]")
    parser.add_argument("--sample", type=int, default=30000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--themes", help="Comma-separated mapped theme names; sample remains unbiased")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--report", type=Path, default=ROOT / "reports/puzzle_check.md")
    parser.add_argument("--baseline", type=Path, help="Prior report JSON for before/after comparison")
    parser.add_argument("--verdicts", type=Path, help="Independently reviewed disagreement verdicts JSON")
    args = parser.parse_args()
    themes = list(dict.fromkeys(theme.strip() for theme in args.themes.split(",") if theme.strip())) if args.themes else list(THEME_MAP)
    unknown = set(themes) - THEME_MAP.keys()
    if unknown or args.sample < 1 or args.workers < 1:
        parser.error(f"Invalid themes/sample/workers (unknown themes: {sorted(unknown)})")
    try:
        path = resolve_input(args.input)
        started = time.perf_counter()
        sample, total, all_themes = sample_puzzles(path, args.sample, args.seed)
        if not sample:
            raise ValueError("CSV contains no puzzles")
        print(f"Sampled {len(sample):,} of {total:,} puzzles; validating", flush=True)
        metrics, peaks = evaluate_sample(sample, themes, args.workers)
        metadata = {
            "input": str(path), "seed": args.seed, "sample": len(sample), "dataset_rows": total,
            "sample_hash": hashlib.sha256("\n".join(p.puzzle_id for p in sample).encode()).hexdigest(),
            "runtime_seconds": time.perf_counter() - started,
            "peak_mib": sum(peaks.values()) / (1024 ** 2), "workers": args.workers,
            "unmapped_themes": sorted(all_themes - THEME_MAP.keys()),
        }
        baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline else None
        verdicts = json.loads(args.verdicts.read_text(encoding="utf-8")) if args.verdicts else None
        write_report(args.report, metadata, metrics, baseline, verdicts)
        print("theme | n | recall | fires | precision")
        for metric in metrics:
            row = metric.summary()
            print(f"{row['theme']} | {row['tagged']} | {percent(row['recall'])} | {row['fires']} | {percent(row['precision'])}")
        print(f"Report: {args.report}")
        return 0
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
