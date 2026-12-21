"""API-edge schemas for client evidence, converted to internal dataclasses."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.evidence.config import MAX_AFTER_LINES, MAX_BEFORE_LINES, MAX_CP, MAX_PV_PLIES
from backend.evidence.types import EvidencePack, Line, Threat


class LineSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cp: int | None = None
    mate: int | None = None
    depth: int = Field(ge=0)
    pv: list[str] = Field(max_length=MAX_PV_PLIES)

    @field_validator("cp")
    @classmethod
    def clamp_cp(cls, cp: int | None) -> int | None:
        return None if cp is None else max(-MAX_CP, min(MAX_CP, cp))

    def to_line(self) -> Line:
        return Line(self.cp, self.mate, self.depth, list(self.pv))


class ThreatSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fen: str
    line: LineSchema


class EvidencePackSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fen_before: str
    move_uci: str
    engine: str | dict[str, Any]
    depth_reached: int = Field(ge=0)
    before_lines: list[LineSchema] = Field(max_length=MAX_BEFORE_LINES)
    after_lines: list[LineSchema] = Field(max_length=MAX_AFTER_LINES)
    threat: ThreatSchema | None = None

    def to_pack(self) -> EvidencePack:
        threat = Threat(self.threat.fen, self.threat.line.to_line()) if self.threat else None
        return EvidencePack(
            fen_before=self.fen_before,
            move_uci=self.move_uci,
            engine=self.engine,
            depth_reached=self.depth_reached,
            before_lines=[line.to_line() for line in self.before_lines],
            after_lines=[line.to_line() for line in self.after_lines],
            threat=threat,
        )
