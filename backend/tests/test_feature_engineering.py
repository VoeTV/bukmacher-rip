"""Testy budowy cech."""
from __future__ import annotations

from app.ml.probability_model import FEATURE_NAMES
from app.services.feature_engineering import (
    features_from_stats,
    features_to_array,
    label_from_score,
)


class TestFeaturesFromStats:
    def test_returns_all_feature_names(self) -> None:
        feats = features_from_stats({})
        assert set(feats) == set(FEATURE_NAMES)

    def test_diff_form_ppg(self) -> None:
        feats = features_from_stats({"home_form_ppg": 2.0, "away_form_ppg": 1.0})
        assert feats["diff_form_ppg"] == 1.0

    def test_h2h_winrates_sum_to_one(self) -> None:
        feats = features_from_stats(
            {"h2h_home_wins": 3, "h2h_draws": 1, "h2h_away_wins": 1}
        )
        total = (
            feats["h2h_home_winrate"] + feats["h2h_draw_rate"] + feats["h2h_away_winrate"]
        )
        assert abs(total - 1.0) < 1e-9

    def test_zero_h2h_does_not_divide_by_zero(self) -> None:
        feats = features_from_stats(
            {"h2h_home_wins": 0, "h2h_draws": 0, "h2h_away_wins": 0}
        )
        assert 0.0 <= feats["h2h_home_winrate"] <= 1.0

    def test_handles_none_and_empty(self) -> None:
        feats = features_from_stats(
            {"home_form_ppg": None, "away_form_ppg": "", "h2h_home_wins": "NA"}
        )
        # Brakujące pola → wartości domyślne, brak NaN
        for value in feats.values():
            assert value == value  # NaN != NaN; ten check eliminuje NaNy


class TestFeaturesToArray:
    def test_array_length_matches_feature_names(self) -> None:
        feats = features_from_stats({})
        arr = features_to_array(feats)
        assert arr.shape == (len(FEATURE_NAMES),)


class TestLabelFromScore:
    def test_home_win(self) -> None:
        assert label_from_score(2, 1) == "HOME"

    def test_away_win(self) -> None:
        assert label_from_score(0, 3) == "AWAY"

    def test_draw(self) -> None:
        assert label_from_score(1, 1) == "DRAW"
