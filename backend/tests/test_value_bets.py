"""Testy detekcji value-betów."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import List

import pytest

from app.ml.probability_model import ProbabilityModel
from app.services.value_bets import detect_value_bets


def _make_match(match_id: int = 1) -> SimpleNamespace:
    """Lekki stub Match z `pre_match_stats`."""
    return SimpleNamespace(
        id=match_id,
        sport="soccer",
        league="Test League",
        home_team="Home",
        away_team="Away",
        kickoff=datetime.utcnow(),
        finished=False,
        pre_match_stats={
            "home_form_ppg": 2.4,
            "away_form_ppg": 0.7,
            "home_gf_avg": 2.0,
            "home_ga_avg": 0.5,
            "away_gf_avg": 0.6,
            "away_ga_avg": 1.7,
            "h2h_home_wins": 3,
            "h2h_draws": 1,
            "h2h_away_wins": 1,
            "home_injuries": 0,
            "away_injuries": 2,
            "home_rest_days": 5,
            "away_rest_days": 3,
            "importance": 1.5,
        },
    )


def _make_snapshot(provider: str, **odds) -> SimpleNamespace:
    return SimpleNamespace(
        provider=provider,
        market="1X2",
        odds_home=odds.get("home"),
        odds_draw=odds.get("draw"),
        odds_away=odds.get("away"),
        odds_over_2_5=odds.get("over_2_5"),
        odds_under_2_5=odds.get("under_2_5"),
        odds_btts_yes=odds.get("btts_yes"),
        odds_btts_no=odds.get("btts_no"),
    )


class _StubModel(ProbabilityModel):
    """Stub który zawsze zwraca te same prawdopodobieństwa - pozwala
    deterministycznie sprawdzić logikę value bet detection."""

    def __init__(self, predictions: dict) -> None:  # type: ignore[no-untyped-def]
        super().__init__()
        self.trained = True
        self._predictions = predictions

    def predict_all(self, features):  # type: ignore[override, no-untyped-def]
        return dict(self._predictions)


class TestDetectValueBets:
    def test_no_snapshots_returns_empty(self) -> None:
        match = _make_match()
        model = _StubModel({"HOME": 0.9, "DRAW": 0.05, "AWAY": 0.05,
                            "OVER_2_5": 0.6, "UNDER_2_5": 0.4,
                            "BTTS_YES": 0.55, "BTTS_NO": 0.45})
        candidates = detect_value_bets(match, snapshots=[], model=model)
        assert candidates == []

    def test_value_bet_with_high_confidence_passes(self) -> None:
        # P=0.85, kurs=1.5 -> EV = 0.85*1.5 - 1 = 0.275 > 0, p > 0.75 -> pass
        match = _make_match()
        model = _StubModel({"HOME": 0.85, "DRAW": 0.10, "AWAY": 0.05,
                            "OVER_2_5": 0.30, "UNDER_2_5": 0.70,
                            "BTTS_YES": 0.30, "BTTS_NO": 0.70})
        snaps = [_make_snapshot("bet365", home=1.5, draw=4.0, away=8.0,
                                under_2_5=1.4, btts_no=1.4)]
        candidates = detect_value_bets(match, snaps, model)
        selections = {c.selection for c in candidates}
        assert "HOME" in selections

    def test_filtered_by_min_confidence(self) -> None:
        # P=0.7 < 0.75 -> nie powinien przejść mimo dodatniego EV
        match = _make_match()
        model = _StubModel({"HOME": 0.70, "DRAW": 0.20, "AWAY": 0.10,
                            "OVER_2_5": 0.30, "UNDER_2_5": 0.70,
                            "BTTS_YES": 0.30, "BTTS_NO": 0.70})
        snaps = [_make_snapshot("bet365", home=2.0)]
        candidates = detect_value_bets(match, snaps, model, min_confidence=0.75)
        assert all(c.selection != "HOME" for c in candidates)

    def test_filtered_by_negative_ev(self) -> None:
        # P=0.8, kurs=1.1 -> EV = 0.8*1.1 - 1 = -0.12 -> odrzucony
        match = _make_match()
        model = _StubModel({"HOME": 0.80, "DRAW": 0.15, "AWAY": 0.05,
                            "OVER_2_5": 0.30, "UNDER_2_5": 0.70,
                            "BTTS_YES": 0.30, "BTTS_NO": 0.70})
        snaps = [_make_snapshot("bet365", home=1.1)]
        candidates = detect_value_bets(match, snaps, model)
        assert all(c.selection != "HOME" for c in candidates)

    def test_aggregates_avg_and_best_odds(self) -> None:
        match = _make_match()
        model = _StubModel({"HOME": 0.85, "DRAW": 0.10, "AWAY": 0.05,
                            "OVER_2_5": 0.30, "UNDER_2_5": 0.70,
                            "BTTS_YES": 0.30, "BTTS_NO": 0.70})
        snaps = [
            _make_snapshot("bet365", home=1.40),
            _make_snapshot("sts", home=1.50),
            _make_snapshot("unibet", home=1.60),
        ]
        candidates = detect_value_bets(match, snaps, model)
        home = next(c for c in candidates if c.selection == "HOME")
        assert home.best_odds == pytest.approx(1.60, abs=1e-3)
        assert home.avg_odds == pytest.approx(1.50, abs=1e-3)

    def test_rationale_contains_h2h_and_form(self) -> None:
        match = _make_match()
        model = _StubModel({"HOME": 0.85, "DRAW": 0.10, "AWAY": 0.05,
                            "OVER_2_5": 0.30, "UNDER_2_5": 0.70,
                            "BTTS_YES": 0.30, "BTTS_NO": 0.70})
        snaps = [_make_snapshot("bet365", home=1.5)]
        candidates = detect_value_bets(match, snaps, model)
        home = next(c for c in candidates if c.selection == "HOME")
        assert "diff_form_ppg" in home.rationale
        assert "h2h_home_winrate" in home.rationale
