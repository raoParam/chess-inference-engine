"""Data models for the Chess Inference Engine backend.

Layer: Global Data Models / Cross-cutting
Responsibility: Defines typed data structures (Dataclasses and Pydantic BaseModels)
representing the contracts between Layer 1 (Facts), Layer 2 (Inference),
Layer 3 (Classification), Layer 4 (Explanation), and the API layer.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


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


@dataclass
class StockfishResult:
    """Result of Stockfish calculation on a given position."""
    eval: float
    best_move: str
    pv: List[str]
    depth: int
    mate_in: Optional[int] = None
    alt_evals: List[float] = field(default_factory=list)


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
    player_level: str
    analysis_degraded: bool = False
    analysis_stage: int = 1
    analysis_depth: int = 15
    opening_name: Optional[str] = None
    opening_book_hit: bool = False
    book_moves: List[str] = Field(default_factory=list)
    eval_source: str = "stockfish"
    ep_loss: float = 0.0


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
    best_move: str = ""             # UCI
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
    player_level: str = "intermediate"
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
    player_level: str = "intermediate"
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"
    classification_override: Optional[str] = None


class AnalyzeGameRequest(BaseModel):
    """Request schema for POST /analyze/game."""
    pgn: str
    player_level: str = "intermediate"
    use_llm: bool = False
    api_key: Optional[str] = None
    user_provider: Optional[str] = "gemini"
    positions: Optional[List[ClientPositionEval]] = None


class AnalyzeGameEvalsRequest(BaseModel):
    pgn: str
    player_level: str = "intermediate"
    positions: List[ClientPositionEval] = Field(..., max_length=700)



class GameAnalysisResponse(BaseModel):
    """Response schema for POST /analyze/game."""
    game_id: str
    moves: List[MoveAnalysisSchema]
    summary: GameAnalysisSummarySchema
    opening_name: Optional[str] = None
    opening_eco: Optional[str] = None
