"""Detektor value betów: porównuje P(model) z kursami bukmacherów.

Definicje:
- **value bet** = `P(model) * kurs_średni > 1` (dodatnia oczekiwana wartość).
- **typ kwalifikowany** = value bet + `P(model) >= MIN_CONFIDENCE`
  (z konfiguracji, default 0.75).

Dla każdego rynku z `SELECTIONS` agregujemy kursy ze wszystkich dostępnych
snapshotów (różni bukmacherzy) i liczymy `avg_odds` (do wyceny EV) oraz
`best_odds` (do faktycznego obstawienia).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from app.core.config import get_settings
from app.db.models import Match, OddsSnapshot
from app.ml.probability_model import SELECTIONS, ProbabilityModel
from app.services.feature_engineering import features_from_match
from app.services.stake_kelly import fractional_kelly


# Mapa: nazwa selectionu -> nazwa atrybutu na OddsSnapshot z odpowiednim kursem.
_ODDS_FIELDS: Dict[str, str] = {
    "HOME": "odds_home",
    "DRAW": "odds_draw",
    "AWAY": "odds_away",
    "OVER_2_5": "odds_over_2_5",
    "UNDER_2_5": "odds_under_2_5",
    "BTTS_YES": "odds_btts_yes",
    "BTTS_NO": "odds_btts_no",
}


@dataclass
class TipCandidate:
    """Wynik analizy pojedynczego rynku dla pojedynczego meczu."""

    match_id: int
    selection: str
    probability: float
    avg_odds: float
    best_odds: float
    expected_value: float
    suggested_stake_pct: float
    confidence: float = field(init=False)
    rationale: Dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # confidence = probability w naszym modelu (po kalibracji Platta);
        # zostawiamy osobne pole na wypadek dodania heurystyk (np. injuries penalty).
        self.confidence = self.probability


def _aggregate_odds(
    snapshots: Iterable[OddsSnapshot], selection: str
) -> Optional[tuple[float, float]]:
    """Zwraca `(avg_odds, best_odds)` po wszystkich providerach lub None."""
    field_name = _ODDS_FIELDS[selection]
    values = [
        getattr(snap, field_name)
        for snap in snapshots
        if getattr(snap, field_name) is not None and getattr(snap, field_name) > 1.0
    ]
    if not values:
        return None
    avg = sum(values) / len(values)
    best = max(values)
    return float(avg), float(best)


def detect_value_bets(
    match: Match,
    snapshots: Iterable[OddsSnapshot],
    model: ProbabilityModel,
    min_confidence: Optional[float] = None,
) -> List[TipCandidate]:
    """Generuje listę typów-kandydatów dla jednego meczu.

    Args:
        match: obiekt Match z `pre_match_stats`.
        snapshots: kursy z różnych bukmacherów dla tego meczu.
        model: wytrenowany `ProbabilityModel`.
        min_confidence: próg P (default z konfiguracji).

    Returns:
        Lista TipCandidate spełniających warunki value bet + confidence.
    """
    if min_confidence is None:
        min_confidence = get_settings().min_confidence

    snapshots = list(snapshots)
    if not snapshots:
        return []

    features = features_from_match(match)
    probabilities = model.predict_all(features)

    candidates: List[TipCandidate] = []
    for selection in SELECTIONS:
        odds = _aggregate_odds(snapshots, selection)
        if odds is None:
            continue
        avg_odds, best_odds = odds
        p = probabilities[selection]
        ev = p * avg_odds - 1.0  # EV w jednostkach stawki

        if p < min_confidence or ev <= 0:
            continue

        stake_pct = fractional_kelly(p, best_odds)
        rationale = _build_rationale(features, selection)

        candidates.append(
            TipCandidate(
                match_id=match.id,
                selection=selection,
                probability=p,
                avg_odds=round(avg_odds, 3),
                best_odds=round(best_odds, 3),
                expected_value=round(ev, 4),
                suggested_stake_pct=round(stake_pct, 4),
                rationale=rationale,
            )
        )
    return candidates


def _build_rationale(features: Dict[str, float], selection: str) -> Dict[str, float]:
    """Wybiera czytelne uzasadnienie z cech (do wyświetlenia we frontendzie)."""
    return {
        "diff_form_ppg": round(features["diff_form_ppg"], 3),
        "h2h_home_winrate": round(features["h2h_home_winrate"], 3),
        "h2h_away_winrate": round(features["h2h_away_winrate"], 3),
        "diff_injuries": round(features["diff_injuries"], 3),
        "diff_rest_days": round(features["diff_rest_days"], 3),
        "importance": round(features["importance"], 3),
        "selection": selection,  # type: ignore[dict-item]
    }
