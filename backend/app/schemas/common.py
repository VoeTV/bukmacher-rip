"""Wspólne schematy Pydantic używane przez wiele endpointów."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class MatchSummary(BaseModel):
    """Skrócona reprezentacja meczu - używana w odpowiedzi z typami."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sport: str
    league: str
    home_team: str
    away_team: str
    kickoff: datetime
    finished: bool = False
    home_score: Optional[int] = None
    away_score: Optional[int] = None


class ConfidenceLevel(BaseModel):
    """Mapowanie liczbowego confidence na etykietę."""

    value: float = Field(ge=0.0, le=1.0)
    label: str  # HIGH / MEDIUM / LOW

    @classmethod
    def from_float(cls, value: float) -> "ConfidenceLevel":
        if value >= 0.85:
            label = "HIGH"
        elif value >= 0.75:
            label = "MEDIUM"
        else:
            label = "LOW"
        return cls(value=round(value, 4), label=label)
