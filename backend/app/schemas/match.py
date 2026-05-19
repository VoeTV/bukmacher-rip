"""Schematy odpowiedzi dla `/api/matches`."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import MatchSummary


class OddsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    provider: str
    market: str
    odds_home: Optional[float] = None
    odds_draw: Optional[float] = None
    odds_away: Optional[float] = None
    odds_over_2_5: Optional[float] = None
    odds_under_2_5: Optional[float] = None
    odds_btts_yes: Optional[float] = None
    odds_btts_no: Optional[float] = None
    fetched_at: datetime


class MatchDetail(MatchSummary):
    pre_match_stats: Dict[str, Any] = Field(default_factory=dict)
    odds_snapshots: List[OddsOut] = Field(default_factory=list)
