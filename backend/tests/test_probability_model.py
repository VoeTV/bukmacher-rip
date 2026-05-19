"""Testy modelu prawdopodobieństwa."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app.ml.probability_model import (
    LABELS_1X2,
    SELECTIONS,
    PoissonParameters,
    ProbabilityModel,
)


class TestPoissonParameters:
    def test_market_probabilities_sum_to_one_for_btts(self) -> None:
        poisson = PoissonParameters()
        probs = poisson.market_probabilities(lam_home=1.4, lam_away=1.1)
        # YES + NO = 1.0
        assert probs["BTTS_YES"] + probs["BTTS_NO"] == pytest.approx(1.0, abs=1e-3)

    def test_market_probabilities_sum_to_one_for_over_under(self) -> None:
        poisson = PoissonParameters()
        probs = poisson.market_probabilities(lam_home=1.5, lam_away=1.5)
        assert probs["OVER_2_5"] + probs["UNDER_2_5"] == pytest.approx(1.0, abs=1e-3)

    def test_higher_lambdas_increase_over_2_5(self) -> None:
        poisson = PoissonParameters()
        low = poisson.market_probabilities(0.5, 0.5)["OVER_2_5"]
        high = poisson.market_probabilities(2.5, 2.0)["OVER_2_5"]
        assert high > low > 0.0

    def test_expected_goals_clipped(self) -> None:
        poisson = PoissonParameters()
        # ekstremalne wartości powinny być scisniete do bezpiecznego zakresu
        lam_h, lam_a = poisson.expected_goals(home_gf=999.0, home_ga=0.0001, away_gf=999.0, away_ga=0.0001)
        assert 0.15 <= lam_h <= 5.0
        assert 0.15 <= lam_a <= 5.0


class TestProbabilityModel:
    def test_predict_1x2_sums_to_one(self, trained_model: ProbabilityModel, sample_features: dict) -> None:
        probs = trained_model.predict_1x2(sample_features)
        assert set(probs) == set(LABELS_1X2)
        assert sum(probs.values()) == pytest.approx(1.0, abs=1e-3)

    def test_predict_all_returns_all_selections(
        self, trained_model: ProbabilityModel, sample_features: dict
    ) -> None:
        probs = trained_model.predict_all(sample_features)
        assert set(probs) == set(SELECTIONS)
        for selection, p in probs.items():
            assert 0.0 <= p <= 1.0, f"{selection}={p}"

    def test_predict_without_fit_raises(self, sample_features: dict) -> None:
        model = ProbabilityModel()
        with pytest.raises(RuntimeError):
            model.predict_1x2(sample_features)

    def test_too_few_samples_raises(self) -> None:
        with pytest.raises(ValueError):
            ProbabilityModel().fit(np.zeros((5, 13)), ["HOME"] * 5)

    def test_save_and_load_roundtrip(
        self, trained_model: ProbabilityModel, sample_features: dict, tmp_path
    ) -> None:
        trained_model.save(tmp_path)
        loaded = ProbabilityModel.load(tmp_path)
        a = trained_model.predict_1x2(sample_features)
        b = loaded.predict_1x2(sample_features)
        for label in LABELS_1X2:
            assert a[label] == pytest.approx(b[label], abs=1e-9)

    def test_load_missing_artifact_raises(self, tmp_path) -> None:
        with pytest.raises(FileNotFoundError):
            ProbabilityModel.load(tmp_path)

    def test_strong_home_favors_home(self, trained_model: ProbabilityModel) -> None:
        # Silny gospodarz powinien mieć wyższe P(HOME) niż P(AWAY).
        from app.services.feature_engineering import features_from_stats

        feats = features_from_stats(
            {
                "home_form_ppg": 2.6,
                "away_form_ppg": 0.6,
                "home_gf_avg": 2.0,
                "home_ga_avg": 0.5,
                "away_gf_avg": 0.6,
                "away_ga_avg": 1.7,
                "h2h_home_wins": 4,
                "h2h_draws": 0,
                "h2h_away_wins": 1,
                "home_injuries": 0,
                "away_injuries": 3,
                "home_rest_days": 6,
                "away_rest_days": 2,
                "importance": 2.0,
            }
        )
        probs = trained_model.predict_1x2(feats)
        assert probs["HOME"] > probs["AWAY"]
