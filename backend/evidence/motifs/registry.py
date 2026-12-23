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
    trace: dict | None = None,
) -> list[MotifEvidence]:
    # Imports register detectors without running any chess computation at import time.
    from backend.evidence.motifs import attacks, defenders, exchanges, forcing, forks, lines, material, mate_generic, mates, pins  # noqa: F401

    evidence = []
    for context in contexts(verified_pack, timelines, ledgers):
        if line_names is not None and context.name not in line_names:
            continue
        for identifier, detector in _DETECTORS.items():
            rejected = trace["motifs"]["rejected"] if trace is not None else None
            count = len(rejected) if rejected is not None else 0
            finding = detector(context) if rejected is None else detector(context, trace=rejected)
            if rejected is not None and finding is None and len(rejected) == count:
                context.reject(rejected, identifier, "No matching candidate in the line")
            if finding is not None:
                sacrificing = verified_pack.compensation.get(context.name)
                actor = context.boards[finding.ply_index].turn
                actor_name = "white" if actor else "black"
                if sacrificing == actor_name and (finding.motif_id in {"hanging_piece", "bad_exchange", "wins_material"} or "loses" in finding.fact.lower()):
                    if rejected is not None:
                        context.reject(rejected, identifier, "PV sacrifice with engine compensation", ply_index=finding.ply_index)
                    continue
                evidence.append(finding)
                if trace is not None:
                    from dataclasses import asdict
                    trace["motifs"]["fired"].append({"id": finding.motif_id, **asdict(finding)})
    return evidence
