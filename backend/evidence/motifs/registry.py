"""Registry for pure motif detectors, run independently on each verified line."""

from collections.abc import Callable

from backend.evidence.motifs.base import LineContext, LineName, contexts
from backend.evidence.types import Ledger, MotifEvidence, Timeline, VerifiedPack

Detector = Callable[[LineContext], MotifEvidence | None]
_DETECTORS: dict[str, Detector] = {}


def motif(motif_id: str) -> Callable[[Detector], Detector]:
    def register(detector: Detector) -> Detector:
        if motif_id in _DETECTORS:
            raise ValueError(f"Duplicate motif: {motif_id}")
        _DETECTORS[motif_id] = detector
        return detector
    return register


def run_all(
    verified_pack: VerifiedPack,
    timelines: dict[LineName, Timeline] | None = None,
    ledgers: dict[LineName, list[Ledger]] | None = None,
    *,
    line_names: set[LineName] | None = None,
) -> list[MotifEvidence]:
    # Imports register detectors without running any chess computation at import time.
    from backend.evidence.motifs import defenders, exchanges, forcing, forks, lines, material, mate_generic, mates, pins  # noqa: F401

    evidence = []
    for context in contexts(verified_pack, timelines, ledgers):
        if line_names is not None and context.name not in line_names:
            continue
        for detector in _DETECTORS.values():
            finding = detector(context)
            if finding is not None:
                evidence.append(finding)
    return evidence
