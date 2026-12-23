"""Measure the offline verified explanation path on 100 golden evidence packs."""

import argparse
import sys
from itertools import cycle, islice
from pathlib import Path
from statistics import mean, median, quantiles
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.evidence.judge import build_story
from backend.evidence.verify import verify_pack
from backend.explanation.compose import explain_story
from backend.explanation.guard import guard_verdict
from scripts.golden_report import cases, pack_case


def peak_resident_bytes() -> int:
    """Process high-water resident memory, including imported dependencies."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        current_process = ctypes.windll.kernel32.GetCurrentProcess
        current_process.restype = wintypes.HANDLE
        get_info = ctypes.windll.psapi.GetProcessMemoryInfo
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        if not get_info(current_process(), ctypes.byref(counters), counters.cb):
            raise OSError("GetProcessMemoryInfo failed")
        return counters.PeakWorkingSetSize
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=100)
    options = parser.parse_args()
    if options.count < 2:
        parser.error("--count must be at least 2")
    fixtures = cases()
    timings = []
    accepted = 0
    initial_peak = peak_resident_bytes()
    for case in islice(cycle(fixtures), options.count):
        start = perf_counter()
        verified = verify_pack(pack_case(case))
        story = build_story(verified, case["classification_expected"])
        draft, source = explain_story(story, use_llm=False)
        valid, reason = guard_verdict(draft, story, check_copy=False)
        timings.append((perf_counter() - start) * 1000)
        if not valid or source != "template":
            raise RuntimeError(f"{case['id']}: {reason}")
        accepted += 1

    print(f"Packs: {options.count} ({len(fixtures)} distinct golden positions, repeated)")
    print(f"Verified deterministic drafts: {accepted}/{options.count}")
    print(f"Total time: {sum(timings) / 1000:.2f} s")
    print(f"Mean: {mean(timings):.2f} ms")
    print(f"p50: {median(timings):.2f} ms")
    print(f"p95: {quantiles(timings, n=20, method='inclusive')[-1]:.2f} ms")
    print(f"Max: {max(timings):.2f} ms")
    print(f"Initial process peak RSS: {initial_peak / 2**20:.2f} MiB")
    print(f"Peak process RSS: {peak_resident_bytes() / 2**20:.2f} MiB")


if __name__ == "__main__":
    main()
