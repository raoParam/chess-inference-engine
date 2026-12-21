"""Data models for the Chess Inference Engine backend.

Layer: Global Data Models / Cross-cutting
Responsibility: Defines typed data structures (Dataclasses and Pydantic BaseModels)
representing the contracts between Layer 1 (Facts), Layer 2 (Inference),
Layer 3 (Classification), Layer 4 (Explanation), and the API layer.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional
from pydantic import AliasChoices, BaseModel, Field, field_validator
from backend.evidence.pack import EvidencePackSchema, ThreatSchema


class ChessComProfileSchema(BaseModel):
    username: str
    name: Optional[str] = None
    avatar: Optional[str] = None
    title: Optional[str] = None
    country: Optional[str] = None
    location: Optional[str] = None
    followers: int = 0
    joined: Optional[int] = None
    last_online: Optional[int] = None
    is_streamer: bool = False
    url: Optional[str] = None


class ChessComPlayerSchema(BaseModel):
    username: str
    rating: Optional[int] = None


class ChessComStatsSchema(BaseModel):
    wins: int = 0
    losses: int = 0
    draws: int = 0
    unknown: int = 0
    win_rate: Optional[float] = None


class ChessComGameSchema(BaseModel):
    uuid: str
    url: str
    pgn: Optional[str] = None
    fen: Optional[str] = None
    white: ChessComPlayerSchema
    black: ChessComPlayerSchema
    player_color: Optional[Literal["white", "black"]] = None
    player_result: Literal["win", "loss", "draw", "unknown"] = "unknown"
    result: Optional[str] = None
    winner: Optional[str] = None
    time_control: Optional[str] = None
    time_class: Optional[str] = None
    rules: Optional[str] = None
    rated: bool = False
    opening_name: Optional[str] = None
    eco: Optional[str] = None
    end_time: Optional[int] = None


class ChessComGamesResponse(BaseModel):
    username: str
    profile: ChessComProfileSchema
    games: List[ChessComGameSchema]
    synced_count: int
    archived_count: int
    cache_hit: bool = False
    year: Optional[int] = None
    month: Optional[int] = None
    stats: ChessComStatsSchema = Field(default_factory=ChessComStatsSchema)


# ==========================================
# Dataclasses
# ==========================================

@dataclass
class PositionDelta:
    """Represents objective observations extracted from before/after board states."""
    # Move info
    move_uci: str
    move_san: str
    color: str
    piece_moved: str
    from_square: str
    to_square: str
    captured_piece: Optional[str]

    # Attack changes
    new_attackers_on_moved_piece: List[str]
    removed_attackers_on_moved_piece: List[str]
    new_pieces_attacked_by_move: List[str]
    removed_pieces_attacked_by_move: List[str]

    # Defender changes
    pieces_losing_defenders: List[Dict]
    pieces_gaining_defenders: List[Dict]

    # Line changes
    opened_files: List[str]
    closed_files: List[str]
    opened_diagonals: List[str]
    closed_diagonals: List[str]

    # Mobility
    mobility_delta: int

    # King safety
    king_safety_delta: int

    # Material
    material_delta: int

    # Tactical flags
    pins_created: List[str]
    forks_created: List[str]
    discoveries_created: List[str]
    skewers_created: List[str]
    checks_available: bool

    # Tactical evaluation helpers
    moved_piece_attacked: bool
    moved_piece_attacker_value: Optional[int]
    moved_piece_defender_count_after: int
    piece_moved_value: int

    # Pawn structure
    new_isolated_pawns: List[str]
    new_doubled_pawns: List[str]
    new_passed_pawns: List[str]

    # Meta
    castling_rights_changed: bool
    is_check: bool
    is_castling: bool
    is_en_passant: bool
    is_promotion: bool
    is_checkmate: bool = False


@dataclass
class StockfishResult:
    """Result of Stockfish calculation on a given position."""
    eval: float
    best_move: str
    pv: List[str]
    depth: int
    mate_in: Optional[int] = None
    alt_evals: List[float] = field(default_factory=list)
    candidate_evals: Dict[str, float] = field(default_factory=dict)


@dataclass
class ConceptMatch:
    """A chess concept matched against position facts."""
    concept_id: str
    confidence: str
    evidence: List[str]
    disqualifiers_present: List[str] = field(default_factory=list)


# ==========================================
# Pydantic Schemas (API Serialization)
# ==========================================

class PositionDeltaSchema(BaseModel):
    """Pydantic schema for PositionDelta serialization."""
    move_uci: str
    move_san: str
    color: str
    piece_moved: str
    from_square: str
    to_square: str
    captured_piece: Optional[str] = None

    new_attackers_on_moved_piece: List[str] = Field(default_factory=list)
    removed_attackers_on_moved_piece: List[str] = Field(default_factory=list)
    new_pieces_attacked_by_move: List[str] = Field(default_factory=list)
    removed_pieces_attacked_by_move: List[str] = Field(default_factory=list)

    pieces_losing_defenders: List[Dict] = Field(default_factory=list)
    pieces_gaining_defenders: List[Dict] = Field(default_factory=list)

    opened_files: List[str] = Field(default_factory=list)
    closed_files: List[str] = Field(default_factory=list)
    opened_diagonals: List[str] = Field(default_factory=list)
    closed_diagonals: List[str] = Field(default_factory=list)

    mobility_delta: int = 0
    king_safety_delta: int = 0
    material_delta: int = 0

    pins_created: List[str] = Field(default_factory=list)
    forks_created: List[str] = Field(default_factory=list)
    discoveries_created: List[str] = Field(default_factory=list)
    skewers_created: List[str] = Field(default_factory=list)
    checks_available: bool = False

    moved_piece_attacked: bool = False
    moved_piece_attacker_value: Optional[int] = None
    moved_piece_defender_count_after: int = 0
    piece_moved_value: int = 0

    new_isolated_pawns: List[str] = Field(default_factory=list)
    new_doubled_pawns: List[str] = Field(default_factory=list)
    new_passed_pawns: List[str] = Field(default_factory=list)

    castling_rights_changed: bool = False
    is_check: bool = False
    is_checkmate: bool = False
    is_castling: bool = False
    is_en_passant: bool = False
    is_promotion: bool = False


class ConceptMatchSchema(BaseModel):
    """Pydantic schema for matched chess concepts."""
    concept_id: str
    confidence: str
    evidence: List[str] = Field(default_factory=list)
    disqualifiers_present: List[str] = Field(default_factory=list)


class MoveAnalysisSchema(BaseModel):
    """Pydantic schema for single move analysis response."""
    move_san: str
    move_uci: str
    classification: str
    eval_before: float
    eval_after: float
    eval_delta: float
    best_move: str
    best_move_explanation: str
    continuation: List[str] = Field(default_factory=list)
    continuation_san: str = ""
    position_delta: PositionDeltaSchema
    concepts_matched: List[ConceptMatchSchema] = Field(default_factory=list)
    reasoning_chain: List[str] = Field(default_factory=list)
    explanation: str
    lesson: str
    explanation_source: str
    rate_limited: bool = False
    analysis_degraded: bool = False
    analysis_stage: int = 1
    analysis_depth: int = 15
    opening_name: Optional[str] = None
    opening_book_hit: bool = False
    book_moves: List[str] = Field(default_factory=list)
    eval_source: str = "stockfish"
    ep_loss: float = 0.0
    headline: str = ""
    because: str = ""
    line: str = ""
    story_type: Optional[str] = None
    confidence: Optional[float] = None
    warnings: List[str] = Field(default_factory=list)


class GameAnalysisSummarySchema(BaseModel):
    """Pydantic schema for game-level review summary."""
    total_blunders: int
    total_mistakes: int
    total_inaccuracies: int
    key_moments: List[MoveAnalysisSchema] = Field(default_factory=list)
    recurring_weaknesses: List[str] = Field(default_factory=list)
    opening_name: Optional[str] = None
    opening_eco: Optional[str] = None


class ClientLine(BaseModel):
    multipv: int = 1
    depth: int = 0
    cp: Optional[int] = None        # centipawns, White's point of view
    mate: Optional[int] = None      # positive = White mates
    pv: List[str] = Field(default_factory=list, max_length=20)   # UCI moves

    @field_validator("cp")
    @classmethod
    def clamp_cp(cls, v: Optional[int]) -> Optional[int]:
        if v is not None:
            return max(-10000, min(10000, v))
        return v


class ClientPositionEval(BaseModel):
    fen: str
    depth: int = 0
    cp: Optional[int] = None
    mate: Optional[int] = None
    best_move: str = Field(default="", validation_alias=AliasChoices("best_move", "bestMove"))
    pv: List[str] = Field(default_factory=list, max_length=20)
    lines: List[ClientLine] = Field(default_factory=list, max_length=5)
    stage: int = 1

    @field_validator("cp")
    @classmethod
    def clamp_cp(cls, v: Optional[int]) -> Optional[int]:
        if v is not None:
            return max(-10000, min(10000, v))
        return v


class AnalyzeMoveRequest(BaseModel):
    """Request schema for POST /analyze/move."""
    fen_before: str
    move: str
    use_llm: bool = False
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"
    tier: Literal["quick", "deep"] = "deep"
    eval_before: Optional[ClientPositionEval] = None
    eval_after: Optional[ClientPositionEval] = None


class ExplainMoveRequest(BaseModel):
    fen_before: str = Field(max_length=200)
    move: str = Field(max_length=30)
    eval_before: Optional[float] = 0.0
    eval_after: Optional[float] = 0.0
    best_move: Optional[str] = Field(default="", max_length=50)
    pv: List[str] = Field(default_factory=list, max_length=50)  # UCI moves of the best line from the position before the move
    analysis_stage: int = 1
    analysis_depth: int = 0
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"
    classification_override: Optional[str] = None
    evidence_pack: Optional[EvidencePackSchema] = None
    player_level: Optional[str] = "intermediate"


class AnalyzeGameRequest(BaseModel):
    """Request schema for POST /analyze/game."""
    pgn: str
    use_llm: bool = False
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"
    positions: Optional[List[ClientPositionEval]] = None


class AnalyzeGameEvalsRequest(BaseModel):
    pgn: str
    positions: List[ClientPositionEval] = Field(..., max_length=700)



class GameAnalysisResponse(BaseModel):
    """Response schema for POST /analyze/game."""
    game_id: str
    moves: List[MoveAnalysisSchema]
    summary: GameAnalysisSummarySchema
    opening_name: Optional[str] = None
    opening_eco: Optional[str] = None


# ==========================================
# Versioned Evidence Schemas (v1.0)
# ==========================================

class EngineCandidateLineSchema(BaseModel):
    """Alternative engine candidate line from client Stockfish scan."""
    multipv: int = Field(default=1, ge=1)
    depth: int = Field(default=0, ge=0)
    score_cp: Optional[int] = Field(default=None, ge=-10000, le=10000)
    mate_in: Optional[int] = Field(default=None)
    best_move_uci: str = Field(default="", max_length=10)
    best_move_san: Optional[str] = Field(default=None, max_length=15)
    pv: List[str] = Field(default_factory=list, max_length=12)

    @field_validator("pv", mode="before")
    @classmethod
    def bound_legacy_pv(cls, value):
        return value[:12] if isinstance(value, list) and len(value) <= 30 else value


class PositionEvalEvidenceSchema(BaseModel):
    """Engine evaluation facts for a single board position from client engine."""
    score_cp: Optional[int] = Field(default=None, ge=-10000, le=10000)
    mate_in: Optional[int] = Field(default=None)
    depth: int = Field(default=0, ge=0)
    best_move_uci: str = Field(default="", max_length=10)
    best_move_san: Optional[str] = Field(default=None, max_length=15)
    pv: List[str] = Field(default_factory=list, max_length=12)
    alt_lines: List[EngineCandidateLineSchema] = Field(default_factory=list, max_length=5)
    played_line: Optional[EngineCandidateLineSchema] = None

    @field_validator("pv", mode="before")
    @classmethod
    def bound_legacy_pv(cls, value):
        return value[:12] if isinstance(value, list) and len(value) <= 30 else value


class MoveEvidenceSchema(BaseModel):
    """Complete structured evidence for a single executed move."""
    index: int = Field(ge=0)
    turn: Literal["w", "b"]
    san: str = Field(max_length=15)
    uci: str = Field(max_length=10)
    fen_before: str = Field(max_length=150)
    fen_after: str = Field(max_length=150)
    eval_before: PositionEvalEvidenceSchema
    eval_after: PositionEvalEvidenceSchema
    time_spent_ms: Optional[int] = Field(default=None, ge=0)
    stage: Literal[1, 2] = 1
    history_uci: Optional[List[str]] = Field(default=None)
    player_rating: Optional[int] = Field(default=None, ge=100, le=3500)
    threat: Optional[ThreatSchema] = None


class AnalysisEvidenceSchema(BaseModel):
    """Versioned client evidence container for full game inference."""
    schema_version: Literal["1.0"] = "1.0"
    client_engine: Dict[str, Any] = Field(default_factory=dict)
    game_metadata: Optional[Dict[str, str]] = None
    moves: List[MoveEvidenceSchema] = Field(..., min_length=1, max_length=800)


class MoveExplanationItemSchema(BaseModel):
    """Structured explanation and inference result for a single move."""
    index: int
    san: str
    uci: str
    fen_before: str
    fen_after: str
    classification: str
    classification_reason: str
    eval_before: float
    eval_after: float
    eval_delta: float
    ep_loss: float = 0.0
    best_move: str
    best_move_uci: str = ""
    continuation_san: str = ""
    position_delta: PositionDeltaSchema
    concepts_matched: List[ConceptMatchSchema] = Field(default_factory=list)
    reasoning_chain: List[str] = Field(default_factory=list)
    explanation: str
    lesson: str
    explanation_source: Literal["book", "template", "llm"]
    rate_limited: bool = False
    llm_metadata: Optional[Dict[str, str]] = None
    headline: str = ""
    because: str = ""
    line: str = ""
    story_type: Optional[str] = None
    confidence: Optional[float] = None
    warnings: List[str] = Field(default_factory=list)


class ExplanationResponseSchema(BaseModel):
    """Versioned backend response container for game inference."""
    schema_version: Literal["1.0"] = "1.0"
    game_id: str
    summary: GameAnalysisSummarySchema
    moves: List[MoveExplanationItemSchema]
    opening_name: Optional[str] = None
    opening_eco: Optional[str] = None


class MoveAnalysisEvidenceRequest(BaseModel):
    """Request schema for POST /analyze/evidence/move."""
    schema_version: Literal["1.0"] = "1.0"
    move_evidence: MoveEvidenceSchema
    player_level: Optional[str] = "intermediate"
    use_llm: bool = False
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"


class ExplainEvidenceRequest(BaseModel):
    """Request schema for POST /analyze/evidence/explain."""
    schema_version: Literal["1.0"] = "1.0"
    move_evidence: MoveEvidenceSchema
    player_level: Optional[str] = "intermediate"
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"
    classification_override: Optional[str] = None
