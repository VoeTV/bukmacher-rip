"""Konstrukcja wektora cech dla modelu prawdopodobieństwa.

Moduł ma jedno zadanie: zamienić "surową" reprezentację meczu (rekord CSV lub
obiekt `Match` z bazy) na ujednolicony słownik cech zgodny z `FEATURE_NAMES`
z `app.ml.probability_model`.

Centralizujemy tutaj logikę normalizacji i wartości domyślnych - tym samym
trening, predykcja i backtesting korzystają z tej samej transformacji.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping

import numpy as np

from app.db.models import Match
from app.ml.probability_model import FEATURE_NAMES


# Wartości domyślne stosowane gdy w danych brakuje pola - środkowe ligowe.
_DEFAULTS: Dict[str, float] = {
    "home_form_ppg": 1.4,
    "away_form_ppg": 1.4,
    "home_gf_avg": 1.0,
    "home_ga_avg": 1.0,
    "away_gf_avg": 1.0,
    "away_ga_avg": 1.0,
    "h2h_home_wins": 1,
    "h2h_draws": 1,
    "h2h_away_wins": 1,
    "home_injuries": 0,
    "away_injuries": 0,
    "home_rest_days": 4,
    "away_rest_days": 4,
    "importance": 1.0,
}


def _coerce_float(value: Any, default: float) -> float:
    """Konwertuje wartość na float, używając defaultu dla None/''/błędów."""
    if value in (None, "", "NA", "nan"):
        return default
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return default if np.isnan(out) else out


def features_from_stats(stats: Mapping[str, Any]) -> Dict[str, float]:
    """Buduje słownik cech zgodny z `FEATURE_NAMES`.

    Args:
        stats: dowolne mapowanie zawierające klucze pre-match (forma, h2h, ...).
               Brakujące pola dostają wartości domyślne.

    Returns:
        Słownik `{nazwa_cechy: wartość}` o długości `len(FEATURE_NAMES)`.
    """
    g = lambda key: _coerce_float(stats.get(key), _DEFAULTS[key])  # noqa: E731

    home_form = g("home_form_ppg")
    away_form = g("away_form_ppg")
    home_gf = g("home_gf_avg")
    home_ga = g("home_ga_avg")
    away_gf = g("away_gf_avg")
    away_ga = g("away_ga_avg")

    h2h_h = g("h2h_home_wins")
    h2h_d = g("h2h_draws")
    h2h_a = g("h2h_away_wins")
    h2h_total = max(h2h_h + h2h_d + h2h_a, 1.0)

    return {
        "diff_form_ppg": home_form - away_form,
        "home_form_ppg": home_form,
        "away_form_ppg": away_form,
        "home_gf_avg": home_gf,
        "home_ga_avg": home_ga,
        "away_gf_avg": away_gf,
        "away_ga_avg": away_ga,
        "h2h_home_winrate": h2h_h / h2h_total,
        "h2h_away_winrate": h2h_a / h2h_total,
        "h2h_draw_rate": h2h_d / h2h_total,
        "diff_injuries": g("home_injuries") - g("away_injuries"),
        "diff_rest_days": g("home_rest_days") - g("away_rest_days"),
        "importance": g("importance"),
    }


def features_from_match(match: Match) -> Dict[str, float]:
    """Buduje cechy z obiektu ORM `Match`."""
    stats = match.pre_match_stats or {}
    return features_from_stats(stats)


def features_to_array(features: Dict[str, float]) -> np.ndarray:
    """Konwertuje słownik cech na wektor zgodny z kolejnością `FEATURE_NAMES`."""
    return np.array([features[name] for name in FEATURE_NAMES], dtype=float)


def label_from_score(home_score: int, away_score: int) -> str:
    """Mapuje wynik meczu na etykietę 1X2."""
    if home_score > away_score:
        return "HOME"
    if home_score < away_score:
        return "AWAY"
    return "DRAW"
