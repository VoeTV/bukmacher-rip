"""Ranking najlepszych typów na nadchodzący tydzień.

Łączy cztery sygnały w jeden score:

1. **probability** - P(zdarzenie) z naszego modelu (po kalibracji Platta).
2. **expected_value** - przewaga matematyczna względem kursu (`P*odds - 1`).
3. **market_consensus** - zgoda bukmacherów co do ceny rynkowej.
   Niska wariancja kursów między bukmacherami = stabilna, dojrzała linia.
   To jedyny uczciwy substytut "konsensusu typerów" - bukmacherzy mają
   skin in the game i agregują info szybciej niż jakikolwiek typer.
4. **kelly_stake** - znormalizowany udział z fractional Kelly (im wyższy,
   tym większa relatywna pewność / value).

Composite score: ważona suma znormalizowanych komponentów (każdy w [0, 1]).
Wagi są zachowawcze - probability ma najwięcej, bo bez wystarczającego P
nie ma sensu rozważać EV (model może się mylić).

Use case: endpoint `/api/tips/weekly-top` używa tego do sortowania picków
na 7-dniowy horyzont.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import tanh
from statistics import pstdev
from typing import Dict, Iterable, List, Optional

from app.db.models import Match, OddsSnapshot
from app.services.stake_kelly import _MAX_STAKE_FRACTION
from app.services.value_bets import _ODDS_FIELDS, TipCandidate


# Wagi composite score - sumują się do 1.0.
# Probability dominuje (~połowa) bo to fundament; EV i consensus są
# komplementarne, kelly_stake dorzuca info o relatywnej wielkości value.
WEIGHT_PROBABILITY = 0.45
WEIGHT_EXPECTED_VALUE = 0.30
WEIGHT_MARKET_CONSENSUS = 0.15
WEIGHT_KELLY_STAKE = 0.10

# Skala normalizacji EV: tanh(ev * EV_SCALE) -> mapuje EV ~10% na ~0.46,
# EV ~30% na ~0.90. Łagodzi wpływ outlierów (modele mogą mieć overconfident EV).
EV_SCALE = 5.0


@dataclass(frozen=True)
class ScoreBreakdown:
    """Rozbicie composite score na komponenty - do wyświetlenia we frontendzie."""

    probability: float  # P(model), 0..1
    expected_value: float  # EV w jednostkach stawki (może być >0)
    market_consensus: float  # 0..1 (1 = idealna zgoda bukmacherów)
    kelly_stake: float  # udział bankrolla po fractional Kelly, 0..cap
    n_bookmakers: int  # ilu bukmacherów oferowało ten rynek
    composite: float  # finalny ranking score 0..1


@dataclass(frozen=True)
class ScoredPick:
    """TipCandidate wzbogacony o ranking score."""

    candidate: TipCandidate
    score: ScoreBreakdown
    rank: int


def market_consensus(
    snapshots: Iterable[OddsSnapshot],
    selection: str,
) -> tuple[float, int]:
    """Liczy zgodę bukmacherów dla danego rynku.

    Returns:
        Krotka `(consensus, n_bookmakers)`:
        - consensus w przedziale [0, 1] (1 = idealna zgoda).
          Liczone jako `1 - coefficient_of_variation` kursów.
          Jeden bukmacher -> consensus = 1.0 (brak rozjazdu z definicji,
          ale informacja słaba - patrz `n_bookmakers`).
        - n_bookmakers - ilu providerów oferowało ten kurs.
          Frontend powinien penalizować picki z n < 2.
    """
    field_name = _ODDS_FIELDS[selection]
    values = [
        getattr(snap, field_name)
        for snap in snapshots
        if getattr(snap, field_name) is not None and getattr(snap, field_name) > 1.0
    ]
    n = len(values)
    if n == 0:
        return 0.0, 0
    if n == 1:
        # Brak rozjazdu z definicji, ale to nie znaczy "konsensus" - tylko brak danych.
        # Zwracamy umiarkowane 0.5, frontend i tak pokaże n_bookmakers.
        return 0.5, 1
    mean = sum(values) / n
    if mean <= 0:
        return 0.0, n
    cv = pstdev(values) / mean  # coefficient of variation
    consensus = max(0.0, min(1.0, 1.0 - cv))
    return float(consensus), n


def _normalize_kelly(stake_pct: float) -> float:
    """Mapuje stake (0..cap) -> 0..1. Cap z `stake_kelly._MAX_STAKE_FRACTION`."""
    if _MAX_STAKE_FRACTION <= 0:
        return 0.0
    return min(1.0, max(0.0, stake_pct / _MAX_STAKE_FRACTION))


def score_candidate(
    candidate: TipCandidate,
    snapshots: Iterable[OddsSnapshot],
) -> ScoreBreakdown:
    """Liczy composite score dla pojedynczego TipCandidate."""
    consensus, n_bookies = market_consensus(snapshots, candidate.selection)

    # Normalizacja komponentów do [0, 1] przed ważoną sumą.
    p_norm = max(0.0, min(1.0, candidate.probability))
    # EV bywa ujemny tylko w teorii (TipCandidate ma już EV>0), ale zabezpieczamy.
    ev_norm = max(0.0, tanh(candidate.expected_value * EV_SCALE))
    consensus_norm = consensus
    kelly_norm = _normalize_kelly(candidate.suggested_stake_pct)

    composite = (
        WEIGHT_PROBABILITY * p_norm
        + WEIGHT_EXPECTED_VALUE * ev_norm
        + WEIGHT_MARKET_CONSENSUS * consensus_norm
        + WEIGHT_KELLY_STAKE * kelly_norm
    )

    return ScoreBreakdown(
        probability=round(candidate.probability, 4),
        expected_value=round(candidate.expected_value, 4),
        market_consensus=round(consensus, 4),
        kelly_stake=round(candidate.suggested_stake_pct, 4),
        n_bookmakers=n_bookies,
        composite=round(composite, 4),
    )


def rank_weekly_picks(
    candidates: Iterable[TipCandidate],
    matches_by_id: Dict[int, Match],
    *,
    horizon_days: int = 7,
    min_probability: float = 0.55,
    min_expected_value: float = 0.03,
    min_bookmakers: int = 1,
    limit: int = 20,
    now: Optional[datetime] = None,
) -> List[ScoredPick]:
    """Główna funkcja: filtruje + scoruje + sortuje picki na tydzień.

    Args:
        candidates: lista kandydatów z `value_bets.detect_value_bets`.
        matches_by_id: mapa potrzebna do filtrowania po kickoff i pobrania snapshotów.
        horizon_days: ile dni do przodu (default 7).
        min_probability: minimalne P (default 0.55 - łagodniejsze niż dla "pewniaków",
            bo tutaj pokazujemy szerszy ranking, nie tylko HIGH confidence).
        min_expected_value: minimalne EV (default 3% - filtruje słabe value).
        min_bookmakers: minimalna liczba bukmacherów oferujących rynek
            (default 1, w produkcji warto podnieść do 2-3).
        limit: ile picków zwrócić.
        now: punkt odniesienia (do testów).

    Returns:
        Lista ScoredPick posortowana po `composite` malejąco, z `rank` 1..N.
    """
    if now is None:
        now = datetime.utcnow()
    until = now + timedelta(days=horizon_days)

    scored: List[tuple[TipCandidate, ScoreBreakdown]] = []
    for cand in candidates:
        match = matches_by_id.get(cand.match_id)
        if match is None:
            continue
        if not (now <= match.kickoff <= until):
            continue
        if cand.probability < min_probability:
            continue
        if cand.expected_value < min_expected_value:
            continue

        breakdown = score_candidate(cand, match.odds_snapshots)
        if breakdown.n_bookmakers < min_bookmakers:
            continue
        scored.append((cand, breakdown))

    scored.sort(key=lambda pair: pair[1].composite, reverse=True)
    top = scored[:limit]
    return [
        ScoredPick(candidate=cand, score=score, rank=idx + 1)
        for idx, (cand, score) in enumerate(top)
    ]
