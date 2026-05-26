"""Schematy odpowiedzi dla endpointów /api/tips."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ConfidenceLevel, MatchSummary


class TipOut(BaseModel):
    """Pojedynczy typ - odpowiedź dla listy `/tips/today`."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None  # None gdy tip wygenerowany "na żywo" bez persist
    match: MatchSummary
    selection: str
    probability: float = Field(ge=0.0, le=1.0)
    confidence: ConfidenceLevel
    avg_odds: float
    best_odds: float
    expected_value: float
    suggested_stake_pct: float


class TipDetail(TipOut):
    """Rozszerzona wersja typu - z uzasadnieniem."""

    rationale: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None
    settled: bool = False
    won: Optional[bool] = None


class ScoreBreakdownOut(BaseModel):
    """Rozbicie composite score - każdy komponent osobno do UI."""

    probability: float = Field(ge=0.0, le=1.0)
    expected_value: float
    market_consensus: float = Field(ge=0.0, le=1.0)
    kelly_stake: float = Field(ge=0.0)
    n_bookmakers: int = Field(ge=0)
    composite: float = Field(ge=0.0, le=1.0)


class WeeklyTipOut(TipOut):
    """Pick tygodniowy - TipOut + ranking + score components."""

    rank: int = Field(ge=1)
    score: ScoreBreakdownOut


class CouponLeg(BaseModel):
    """Jedno zdarzenie wewnątrz kuponu AKO."""

    match: MatchSummary
    selection: str
    probability: float
    best_odds: float
    expected_value: float


class CouponOut(BaseModel):
    """Kupon AKO."""

    legs: List[CouponLeg]
    combined_probability: float
    combined_odds: float
    expected_value: float
    suggested_stake_pct: float
    suggested_stake_amount: float  # bankroll * stake_pct
    horizon_days: int
    generated_at: datetime
