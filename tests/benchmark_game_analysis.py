"""Local Performance Benchmark for Opening Book Fast Path + Two-Stage Engine Analysis.

Layer: Benchmarking / Performance Audit
Responsibility: Instruments and profiles the end-to-end execution of a full 40-move (80 plies)
chess game analysis request locally, comparing performance WITHOUT BOOK vs WITH BOOK.
"""

import os
import sys
import time
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import chess
from backend.api.routes.analyze import analyze_game
from backend.config import DEEP_ANALYSIS_DEPTH, DEEP_ANALYSIS_MULTIPV, SCREENING_DEPTH, SCREENING_MULTIPV
from backend.engine.opening_book import lookup_opening
from backend.engine.position_parser import parse_pgn
from backend.models import AnalyzeGameRequest, StockfishResult

# Standard 40-move (80-ply) Grandmaster game PGN (Kasparov vs. Topalov, 1999)
SAMPLE_40_MOVE_PGN = """[Event "Hoogovens A Tournament"]
[Site "Wijk aan Zee NED"]
[Date "1999.01.20"]
[Round "4"]
[White "Garry Kasparov"]
[Black "Veselin Topalov"]
[Result "1-0"]
[ECO "B07"]

1. e4 d6 2. d4 Nf6 3. Nc3 g6 4. Be3 Bg7 5. Qd2 c6 6. f3 b5 7. Nge2 Nbd7 8. Bh6 Bxh6
9. Qxh6 Bb7 10. a3 e5 11. O-O-O Qe7 12. Kb1 a6 13. Nc1 O-O-O 14. Nb3 exd4 15. Rxd4 c5
16. Rd1 Nb6 17. g3 Kb8 18. Na5 Ba8 19. Bh3 d5 20. Qf4+ Ka7 21. Rhe1 d4 22. Nd5 Nbxd5
23. exd5 Qd6 24. Rxd4 cxd4 25. Re7+ Kb6 26. Qxd4+ Kxa5 27. b4+ Ka4 28. Qc3 Qxd5
29. Ra7 Bb7 30. Rxb7 Qc4 31. Qxf6 Kxa3 32. Qxa6+ Kxb4 33. c3+ Kxc3 34. Qa1+ Kd2
35. Qb2+ Kd1 36. Bf1 Rd2 37. Rd7 Rxd7 38. Bxc4 bxc4 39. Qxh8 Rd3 40. Qa8 c3 1-0
"""


def _run_single_pass(enable_opening_book: bool = True) -> Dict[str, Any]:
    """Runs a single game analysis pass and measures engine calls and latency."""
    stage1_calls = 0
    stage2_calls = 0
    process_launches = 0

    def mock_popen(*args, **kwargs):
        nonlocal process_launches
        process_launches += 1

        mock_engine = MagicMock()

        def mock_analyse(board, limit=None, multipv=1):
            nonlocal stage1_calls, stage2_calls
            depth = limit.depth if limit else 15
            if depth <= SCREENING_DEPTH:
                stage1_calls += 1
            else:
                stage2_calls += 1

            mock_score = MagicMock()
            mock_score.is_mate.return_value = False
            mock_score.score.return_value = 25

            fen = board.fen()
            if "Rxd4" in fen or "Re7+" in fen or "Ka4" in fen or "cxd4" in fen:
                mock_score.score.return_value = -300

            return [{
                "score": MagicMock(white=MagicMock(return_value=mock_score)),
                "pv": [chess.Move.from_uci("g1f3")],
                "depth": depth,
            }]

        mock_engine.analyse.side_effect = mock_analyse
        return mock_engine

    request_payload = AnalyzeGameRequest(
        pgn=SAMPLE_40_MOVE_PGN,
        player_level="intermediate",
        use_llm=False,
    )

    t_start = time.perf_counter()
    if enable_opening_book:
        with patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish"):
            with patch("chess.engine.SimpleEngine.popen_uci", side_effect=mock_popen):
                res = analyze_game(request_payload)
    else:
        with patch("backend.api.routes.analyze.lookup_opening", return_value=None):
            with patch("backend.engine.stockfish_client._get_stockfish_executable", return_value="dummy_stockfish"):
                with patch("chess.engine.SimpleEngine.popen_uci", side_effect=mock_popen):
                    res = analyze_game(request_payload)
    t_end = time.perf_counter()

    book_hits = sum(1 for m in res.moves if m.opening_book_hit)
    candidates_count = sum(1 for m in res.moves if m.analysis_stage == 2)

    return {
        "book_hits": book_hits,
        "stage1_calls": stage1_calls,
        "stage2_candidates": candidates_count,
        "stage2_calls": stage2_calls,
        "total_evaluations": stage1_calls + stage2_calls,
        "process_launches": process_launches,
        "request_duration": t_end - t_start,
        "opening_name": res.opening_name,
        "opening_eco": res.opening_eco,
    }


def run_benchmark() -> None:
    """Compares game analysis performance WITHOUT BOOK vs WITH BOOK."""
    moves_data = parse_pgn(SAMPLE_40_MOVE_PGN)
    num_plies = len(moves_data)
    fens = [moves_data[0]["fen_before"]] + [m["fen_after"] for m in moves_data]
    unique_fens_count = len(set(chess.Board(f).epd() for f in fens))

    without_book = _run_single_pass(enable_opening_book=False)
    with_book = _run_single_pass(enable_opening_book=True)

    book_hit_pct = (with_book["book_hits"] / num_plies * 100) if num_plies > 0 else 0.0

    print("=" * 60)
    print("OPENING BOOK FAST-PATH PERFORMANCE BENCHMARK")
    print("=" * 60)
    print(f"Game Tested               : Kasparov vs Topalov (1999)")
    print(f"Total Game Moves (Plies)  : {num_plies}")
    print(f"Total Unique Positions    : {unique_fens_count}")
    print(f"Identified Game Opening   : {with_book['opening_name']} ({with_book['opening_eco']})")
    print("-" * 60)
    print("COMPARISON: WITHOUT BOOK vs WITH BOOK")
    print("-" * 60)
    print(f"{'Metric':<30} | {'WITHOUT BOOK':<13} | {'WITH BOOK':<13}")
    print("-" * 60)
    print(f"{'Book Hits':<30} | {0:<13} | {with_book['book_hits']:<13}")
    print(f"{'Book Hit Percentage':<30} | {0.0:<12.1f}% | {book_hit_pct:<12.1f}%")
    print(f"{'Stage 1 Stockfish Calls':<30} | {without_book['stage1_calls']:<13} | {with_book['stage1_calls']:<13}")
    print(f"{'Stage 2 Deep Calls':<30} | {without_book['stage2_calls']:<13} | {with_book['stage2_calls']:<13}")
    print(f"{'Total Stockfish Calls':<30} | {without_book['total_evaluations']:<13} | {with_book['total_evaluations']:<13}")
    print(f"{'Process Launches':<30} | {without_book['process_launches']:<13} | {with_book['process_launches']:<13}")
    print(f"{'Request Total Duration':<30} | {without_book['request_duration']:.4f}s{'':<6} | {with_book['request_duration']:.4f}s")
    print("=" * 60)


if __name__ == "__main__":
    run_benchmark()
