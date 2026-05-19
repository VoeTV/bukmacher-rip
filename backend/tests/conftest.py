"""Wspólne fixtures dla testów."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterator

import numpy as np
import pytest

from app.ml.probability_model import LABELS_1X2, ProbabilityModel
from app.services.feature_engineering import features_from_stats, features_to_array


@pytest.fixture(scope="session")
def trained_model() -> ProbabilityModel:
    """Mały, deterministyczny model wytrenowany na sztucznych danych.

    Używamy seed=42 i ~120 próbek - wystarczy do walidacji shape predykcji
    i właściwości API. NIE jest to test dokładności modelu.
    """
    rng = np.random.default_rng(42)
    n = 150
    rows = []
    labels = []
    for _ in range(n):
        home_form = rng.uniform(0.5, 2.7)
        away_form = rng.uniform(0.5, 2.7)
        stats = {
            "home_form_ppg": home_form,
            "away_form_ppg": away_form,
            "home_gf_avg": rng.uniform(0.7, 2.0),
            "home_ga_avg": rng.uniform(0.5, 1.8),
            "away_gf_avg": rng.uniform(0.7, 2.0),
            "away_ga_avg": rng.uniform(0.5, 1.8),
            "h2h_home_wins": int(rng.integers(0, 5)),
            "h2h_draws": int(rng.integers(0, 3)),
            "h2h_away_wins": int(rng.integers(0, 5)),
            "home_injuries": int(rng.integers(0, 4)),
            "away_injuries": int(rng.integers(0, 4)),
            "home_rest_days": int(rng.integers(2, 8)),
            "away_rest_days": int(rng.integers(2, 8)),
            "importance": float(rng.uniform(0.5, 2.0)),
        }
        feats = features_from_stats(stats)
        rows.append(features_to_array(feats))

        # Etykieta: zalezy od formy + szum -> realistyczna proporcja H/D/A
        score_diff = (home_form - away_form) + rng.normal(0, 0.6)
        if score_diff > 0.4:
            labels.append("HOME")
        elif score_diff < -0.4:
            labels.append("AWAY")
        else:
            labels.append("DRAW")

    X = np.vstack(rows)
    return ProbabilityModel().fit(X, labels)


@pytest.fixture
def sample_features() -> dict:
    """Cechy reprezentujące mecz z lekką przewagą gospodarza."""
    return features_from_stats(
        {
            "home_form_ppg": 2.0,
            "away_form_ppg": 1.0,
            "home_gf_avg": 1.5,
            "home_ga_avg": 0.8,
            "away_gf_avg": 0.9,
            "away_ga_avg": 1.4,
            "h2h_home_wins": 3,
            "h2h_draws": 1,
            "h2h_away_wins": 1,
            "home_injuries": 0,
            "away_injuries": 2,
            "home_rest_days": 5,
            "away_rest_days": 3,
            "importance": 1.5,
        }
    )
