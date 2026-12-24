"""Internal types for the verified move-evidence pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypedDict


ScoreKind = Literal["CP", "MATE", "TERMINAL", "UNKNOWN"]
CausalStatus = Literal[
    "OBSERVED", "SUPPORTED_CAUSAL", "PREEXISTING", "ENABLED",
    "PREVENTED", "EXPOSED", "INCIDENTAL", "REFUTED", "UNKNOWN",
]
ValidationStatus = Literal["VERIFIED", "UNVERIFIED", "REJECTED"]
AssertionKind = Literal["OBSERVATION", "COUNTERFACTUAL", "CAUSAL_EXPLANATION"]
EvidenceLevel = Literal[
    "GEOMETRIC_OBSERVATION", "TACTICAL_EVENT",
    "VERIFIED_CONSEQUENCE", "CAUSAL_EXPLANATION",
]
CausalProofStatus = Literal["PROVEN", "SUPPORTED", "UNPROVEN"]
RootDelta = Literal[
    "EXISTED_AT_ROOT", "CREATED_BY_MOVE", "REMOVED_BY_MOVE",
    "UNCHANGED", "DEMONSTRATED_LATER", "UNKNOWN",
]
RenderStrategy = Literal[
    "DIRECT_TACTIC", "MISSED_DEFENSE", "COUNTERFACTUAL_DIFFERENCE",
    "POSITIONAL_OBSERVATION", "FORCED_MOVE", "EVIDENCE_INSUFFICIENT",
]


@dataclass(frozen=True)
class CausalProofRecord:
    """Explicit evidence linking a root predicate across played and best branches."""
    predicate: str
    root_result: bool | None
    played_after_result: bool | None
    best_after_result: bool | None
    root_delta: RootDelta
    proof_status: CausalProofStatus
    root_fen: str
    played_move_uci: str
    best_move_uci: str | None
    supporting_pv_san: list[str]
    reason: str


@dataclass(frozen=True)
class NormalizedScore:
    """Explicit White-centric evaluation without fabricated neutral 0.0 values."""
    kind: ScoreKind
    cp: int | None = None
    mate: int | None = None
    terminal: Literal["checkmate_white", "checkmate_black", "draw"] | None = None
    depth: int = 0
    source: str = "client"
    pv_complete: bool = True
    proof_status: Literal["VERIFIED", "REPORTED", "TRUNCATED", "UNVERIFIED", "MISSING"] = "VERIFIED"


@dataclass
class Line:
    cp: int | None
    mate: int | None
    depth: int
    pv: list[str]
    mate_verified: bool = False
    pv_complete: bool = True

    @property
    def score_kind(self) -> Literal["MATE", "CP", "UNKNOWN"]:
        if self.mate is not None:
            return "MATE"
        if self.cp is not None:
            return "CP"
        return "UNKNOWN"


@dataclass
class Threat:
    fen: str
    line: Line


@dataclass
class EvidencePack:
    fen_before: str
    move_uci: str
    engine: str | dict[str, Any]
    depth_reached: int
    before_lines: list[Line]
    after_lines: list[Line]
    threat: Threat | None = None
    history_uci: list[str] = field(default_factory=list)
    player_level: str = "intermediate"
    player_rating: int | None = None


@dataclass
class VerifiedPack:
    pack: EvidencePack
    played_line: list[str]
    best_line: list[str]
    reply_line: list[str]
    warnings: list[str]
    confidence: float
    played_eval: Line | None = None
    eval_basis: str = "after_lines[0]"
    compensation: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    evidence_status: Literal["FULL", "PARTIAL", "INVALID"] = "FULL"
    mate_verified: bool = False


@dataclass
class Ply:
    uci: str
    san: str
    side: Literal["white", "black"]
    piece: str
    captured: str | None
    is_check: bool
    is_mate: bool
    legal_replies: int
    forced: bool
    material_after: int
    fen_after: str


@dataclass
class PlyNote:
    uci: str
    san: str
    side: Literal["white", "black"]
    tags: dict[str, Any]


@dataclass
class Timeline:
    plies: list[Ply]
    quiet_end_index: int
    material_swing: int


@dataclass
class PieceFacts:
    piece: str
    attackers: list[str]
    defenders: list[str]
    see_gain: int
    see_loss: int
    status: Literal["hanging", "loose", "attacked_defended", "safe"]


@dataclass
class Pin:
    pinner: str
    pinned: str
    behind: str
    absolute: bool


@dataclass
class Ray:
    slider: str
    front: str
    behind: str


@dataclass
class KingZone:
    king: str
    pawn_shield_count: int
    open_files: list[str]
    castling_rights: dict[str, bool]
    king_in_centre: bool
    attackers_on_zone: dict[str, list[str]]


@dataclass
class PawnStructure:
    isolated: list[str]
    doubled: list[str]
    backward: list[str]
    passed: list[str]
    protected_passed: list[str]
    chain_bases: list[str]
    islands: int
    island_files: list[list[str]]


@dataclass
class Files:
    open: list[str]
    half_open: list[str]


@dataclass
class SideLedger:
    pieces: dict[str, PieceFacts]
    loose_pieces: list[str]
    pins: list[Pin]
    skewers: list[Ray]
    x_rays: list[Ray]
    king_zone: KingZone
    pawn_structure: PawnStructure
    files: Files
    outposts: list[str]
    holes: list[str]
    bishop_pair: bool
    bishop_quality: dict[str, Literal["good", "bad", "neutral"]]
    development_count: int


@dataclass
class Ledger:
    white: SideLedger
    black: SideLedger
    phase: Literal["opening", "middlegame", "endgame"]
    fen: str = ""


@dataclass
class LedgerDelta:
    appeared: dict[str, list[Any]]
    disappeared: dict[str, list[Any]]
    development: dict[str, DevelopmentDelta]


DevelopedPiece = TypedDict("DevelopedPiece", {"piece": str, "from": str, "to": str})


class DevelopmentDelta(TypedDict):
    developed: list[DevelopedPiece]
    undeveloped_now: int


@dataclass
class Countermeasure:
    name: str
    available: bool
    detail: str
    effective: bool | None = None


@dataclass
class Impact:
    material_swing: int
    mate_in: int | None
    ep_swing: float | None


@dataclass
class MotifEvidence:
    motif_id: str
    side: Literal["mover", "opponent"]
    line: Literal["played", "best", "threat"]
    ply_index: int
    squares: list[str]
    pieces: list[str]
    roles: dict[str, Any]
    works_because: list[str]
    countermeasures: list[Countermeasure]
    impact: Impact
    certainty: float
    fact: str
    fact_kind: Literal["verified"] = "verified"
    works_because_kind: Literal["verified"] = "verified"


@dataclass
class StaticFinding:
    feature_id: str
    side: Literal["mover", "opponent"]
    value_played: float
    value_best: float
    gap: float
    phase: Literal["opening", "middlegame", "endgame"]
    fact: str
    hedge: bool = True
    fact_kind: Literal["principle"] = "principle"


@dataclass
class MoveEffect:
    effect_id: str
    fact: str
    squares: list[str]
    pieces: list[str]
    weight: float
    hedge: Literal[False] = False
    line: Literal["played", "best"] = "played"
    fact_kind: Literal["verified"] = "verified"


@dataclass
class RequiredFact:
    text: str
    # Each group contains alternative words or phrases for one required detail.
    groups: list[list[str]]
    scope: Literal["because", "prose", "clause"] = "because"


@dataclass
class ChessClaim:
    claim_id: str
    kind: str
    relation: str
    roles: dict[str, dict[str, str]]
    event_fen: str
    root_fen: str
    position_index: int
    ply_index: int
    line: Literal["played", "best", "threat"]
    temporal_scope: Literal["preexisting", "immediate", "delayed", "not_observed"]
    causal_role: CausalStatus
    move_san: str = ""
    move_uci: str = ""
    provenance: dict[str, Any] = field(default_factory=dict)
    evidence_refs: list[str] = field(default_factory=list)
    certainty: float = 0.0
    validation_status: ValidationStatus = "UNVERIFIED"
    validation_reason: str = ""
    validated: bool = False
    fact: str = ""
    assertion_kind: AssertionKind = "OBSERVATION"
    evidence_level: EvidenceLevel = "GEOMETRIC_OBSERVATION"
    causal_proof_status: CausalProofStatus = "UNPROVEN"
    causal_proof: CausalProofRecord | None = None
    event_side: Literal["pre", "post"] = "post"
    source_kind: Literal["PV_REPLAY", "ROOT_OBSERVATION", "COUNTERFACTUAL"] = "PV_REPLAY"


@dataclass
class CausalComparison:
    root_fen: str
    played_move_uci: str
    best_move_uci: str | None
    primary_relation: CausalStatus
    summary: str
    played_ply_index: int = 0
    trigger_move_san: str | None = None
    evidence_status: Literal["FULL", "PARTIAL", "INVALID"] = "FULL"
    existed_before: bool = False
    in_played: bool = False
    in_best: bool = False
    incidental_claim_ids: list[str] = field(default_factory=list)
    prevented_claim_ids: list[str] = field(default_factory=list)
    exposed_claim_ids: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)


@dataclass
class CoachingPlan:
    plan_id: str
    primary_claim: ChessClaim | None
    supporting_claims: list[ChessClaim]
    causal_comparison: CausalComparison | None
    preferred_san: str
    proof_line_san: list[str]
    evidence_status: Literal["FULL", "PARTIAL", "INVALID"]
    limitations: list[str]
    headline: str = ""
    lesson: str = ""
    classification: str = ""
    mover: Literal["white", "black"] = "white"
    played_san: str = ""
    opening_name: str | None = None
    named_line: str | None = None
    render_strategy: RenderStrategy = "EVIDENCE_INSUFFICIENT"
    fallback_fact: str = ""
    tactic_headline: str = ""
    verified_lesson: str = ""
    escape_summary: str = ""
    prior_defender_note: str = ""
    weak_square_note: str = ""
    better_move_note: str = ""
    key_reply_text: str = ""
    proof_line_source: Literal["played", "best"] = "played"
    proof_line_uci: list[str] = field(default_factory=list)
    cache_version: str = "v4"


@dataclass
class Story:
    type: Literal["TACTICAL", "STATIC", "UNEXPLAINED", "NONE"]
    main: MotifEvidence | StaticFinding | MoveEffect | None
    support: list[MotifEvidence | StaticFinding | MoveEffect]
    proof_line_san: list[str]
    confidence: float
    mover: Literal["white", "black"]
    classification: str
    ep_loss: float
    notes: list[str]
    fen_before: str = ""
    move_uci: str = ""
    proof_squares: list[str] = field(default_factory=list)
    proof_pieces: list[str] = field(default_factory=list)
    best_move_story: Story | None = None
    played_san: str = ""
    preferred_san: str = ""
    allowed_moves: dict[str, str] = field(default_factory=dict)
    required_facts: list[RequiredFact] = field(default_factory=list)
    key_line: list[PlyNote] = field(default_factory=list)
    named_line: str | None = None
    opening_name: str | None = None
    material_swing: int = 0
    claims: list[ChessClaim] = field(default_factory=list)
    causal: CausalComparison | None = None
    coaching_plan: CoachingPlan | None = None
