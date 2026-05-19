"""Bazowe interfejsy i typy dla dostawców danych.

Każdy provider zwraca **znormalizowane** obiekty, niezależnie od tego, jak
wygląda jego natywne API (różne nazwy drużyn, formaty dat, struktury JSON).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class NormalizedOdds:
    """Znormalizowany rekord kursów od jednego bukmachera dla jednego meczu."""

    provider: str
    market: str = "1X2"
    odds_home: Optional[float] = None
    odds_draw: Optional[float] = None
    odds_away: Optional[float] = None
    odds_over_2_5: Optional[float] = None
    odds_under_2_5: Optional[float] = None
    odds_btts_yes: Optional[float] = None
    odds_btts_no: Optional[float] = None
    fetched_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class NormalizedFixture:
    """Znormalizowany rekord meczu wraz z listą kursów."""

    sport: str
    league: str
    home_team: str
    away_team: str
    kickoff: datetime
    odds: List[NormalizedOdds] = field(default_factory=list)
    pre_match_stats: Dict[str, Any] = field(default_factory=dict)
    external_id: Optional[str] = None  # ID po stronie providera


class OddsProvider(ABC):
    """Interfejs źródła kursów."""

    name: str = "abstract"

    @abstractmethod
    def fetch_upcoming(
        self, sport: str = "soccer", regions: str = "eu", days_ahead: int = 7
    ) -> List[NormalizedFixture]:
        """Pobiera nadchodzące mecze + kursy na najbliższe `days_ahead` dni."""


class StatsProvider(ABC):
    """Interfejs źródła statystyk (forma, H2H, kontuzje)."""

    name: str = "abstract"

    @abstractmethod
    def fetch_team_form(self, team: str, last_n: int = 10) -> Dict[str, Any]:
        """Zwraca metryki formy: ppg, gf_avg, ga_avg, win_rate."""

    @abstractmethod
    def fetch_h2h(self, home_team: str, away_team: str, last_n: int = 5) -> Dict[str, int]:
        """Zwraca {home_wins, draws, away_wins} dla ostatnich N spotkań bezpośrednich."""

    @abstractmethod
    def fetch_injuries(self, team: str) -> int:
        """Zwraca liczbę kluczowych zawodników niedostępnych (kontuzje/zawieszenia)."""
