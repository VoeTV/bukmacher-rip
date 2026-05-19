"""Optymalizator kuponu AKO.

Cel: z listy kandydatów (`TipCandidate`) wybrać 5–8 typów (po jednym typie na
mecz) maksymalizujących **iloczyn kursów** przy zachowaniu warunku:

    P(AKO) = ∏ p_i ≥ MIN_AKO_PROBABILITY  (default 0.40)

Algorytm:
1. Filtrujemy kandydatów do horyzontu czasowego (np. 14 dni).
2. Deduplikujemy na poziomie meczu - bierzemy najlepszy EV per match_id.
3. Greedy selection sortowany po `EV * log(odds)` (kompromis: pewność × wypłata).
4. Dorzucamy typy póki ograniczenie `P(AKO) ≥ próg` jest spełnione i zostały
   miejsca (`max_legs`).
5. Walidacja końcowa: jeśli zabrakło legów (np. < `min_legs`) zwracamy pusty kupon.

To NP-podobny problem (knapsack z multiplikatywnym ograniczeniem). Greedy daje
dobre wyniki w praktyce; można rozszerzyć o beam search w `_beam_search`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional

from app.core.config import get_settings
from app.services.stake_kelly import fractional_kelly
from app.services.value_bets import TipCandidate


@dataclass
class Coupon:
    """Wynikowy kupon AKO."""

    legs: List[TipCandidate] = field(default_factory=list)
    combined_probability: float = 0.0
    combined_odds: float = 1.0
    expected_value: float = 0.0
    suggested_stake_pct: float = 0.0

    @property
    def is_empty(self) -> bool:
        return not self.legs

    def to_dict(self) -> dict:
        return {
            "legs": [c.__dict__ for c in self.legs],
            "combined_probability": round(self.combined_probability, 4),
            "combined_odds": round(self.combined_odds, 3),
            "expected_value": round(self.expected_value, 4),
            "suggested_stake_pct": round(self.suggested_stake_pct, 4),
        }


def _dedupe_per_match(candidates: Iterable[TipCandidate]) -> List[TipCandidate]:
    """Pozostawia jeden, najlepszy (po EV) typ na każdy mecz."""
    best_per_match: Dict[int, TipCandidate] = {}
    for cand in candidates:
        cur = best_per_match.get(cand.match_id)
        if cur is None or cand.expected_value > cur.expected_value:
            best_per_match[cand.match_id] = cand
    return list(best_per_match.values())


def _filter_by_horizon(
    candidates: Iterable[TipCandidate],
    kickoffs: Dict[int, datetime],
    horizon_days: int,
    now: datetime,
) -> List[TipCandidate]:
    """Zostawia tylko mecze rozgrywane w przedziale `[now, now + horizon_days]`."""
    until = now + timedelta(days=horizon_days)
    return [c for c in candidates if c.match_id in kickoffs and now <= kickoffs[c.match_id] <= until]


def build_weekly_ako(
    candidates: Iterable[TipCandidate],
    kickoffs: Dict[int, datetime],
    horizon_days: int = 14,
    min_legs: int = 5,
    max_legs: int = 8,
    min_ako_probability: Optional[float] = None,
    now: Optional[datetime] = None,
) -> Coupon:
    """Buduje kupon AKO greedy.

    Args:
        candidates: lista kandydatów z `value_bets.detect_value_bets`.
        kickoffs: mapa `match_id -> kickoff datetime` (do filtrowania horyzontu).
        horizon_days: ile dni do przodu (default 14).
        min_legs: minimum legów - jeśli mniej, zwracamy pusty Coupon.
        max_legs: maksimum legów (typowo 5–8).
        min_ako_probability: próg P(AKO) (default z konfiguracji).
        now: punkt odniesienia (do testów).
    """
    settings = get_settings()
    if min_ako_probability is None:
        min_ako_probability = settings.min_ako_probability
    if now is None:
        now = datetime.utcnow()

    in_horizon = _filter_by_horizon(candidates, kickoffs, horizon_days, now)
    deduped = _dedupe_per_match(in_horizon)
    # Sort: kompromis pewność × atrakcyjność wypłaty
    deduped.sort(
        key=lambda c: c.expected_value * math.log(max(c.best_odds, 1.01)),
        reverse=True,
    )

    selected: List[TipCandidate] = []
    prod_p = 1.0
    prod_odds = 1.0

    for cand in deduped:
        if len(selected) >= max_legs:
            break
        new_prod_p = prod_p * cand.probability
        if new_prod_p < min_ako_probability and len(selected) >= min_legs:
            # nie psuj już dobrego kuponu - poprzestań
            break
        if new_prod_p < min_ako_probability and len(selected) < min_legs:
            # spróbuj jeszcze - może następny ma wyższe p
            continue
        selected.append(cand)
        prod_p = new_prod_p
        prod_odds *= cand.best_odds

    if len(selected) < min_legs:
        return Coupon()  # pusty - nie ma wystarczająco pewnych typów

    ev = prod_p * prod_odds - 1.0
    stake_pct = fractional_kelly(prod_p, prod_odds)

    return Coupon(
        legs=selected,
        combined_probability=prod_p,
        combined_odds=prod_odds,
        expected_value=ev,
        suggested_stake_pct=stake_pct,
    )


def build_daily_singles(
    candidates: Iterable[TipCandidate],
    max_singles: int = 5,
) -> List[TipCandidate]:
    """Wybiera N najpewniejszych typów na dziś jako single (dzisiejsze pewniaki)."""
    deduped = _dedupe_per_match(candidates)
    deduped.sort(key=lambda c: (c.probability, c.expected_value), reverse=True)
    return deduped[:max_singles]
