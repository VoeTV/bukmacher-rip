"""Testy backtestingu."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.services.backtesting import run_backtest


def _tip(probability: float, odds: float, won: bool, days_ago: int = 1, tip_id: int = 1):
    return SimpleNamespace(
        id=tip_id,
        probability=probability,
        best_odds=odds,
        settled=True,
        won=won,
        created_at=datetime.utcnow() - timedelta(days=days_ago),
    )


class TestRunBacktest:
    def test_empty_tips_returns_zero(self) -> None:
        result = run_backtest([], starting_bankroll=1000.0)
        assert result.total_tips == 0
        assert result.profit == 0.0
        assert result.hit_rate == 0.0

    def test_only_winning_increases_bankroll(self) -> None:
        tips = [_tip(0.6, 2.0, won=True, days_ago=2, tip_id=1)]
        result = run_backtest(tips, starting_bankroll=1000.0)
        # quarter-Kelly = 0.05; stake = 50; zysk = 50*(2-1) = 50
        assert result.profit == pytest.approx(50.0, abs=1e-2)
        assert result.hit_rate == 1.0

    def test_only_losing_decreases_bankroll(self) -> None:
        tips = [_tip(0.6, 2.0, won=False, days_ago=2, tip_id=1)]
        result = run_backtest(tips, starting_bankroll=1000.0)
        assert result.profit == pytest.approx(-50.0, abs=1e-2)
        assert result.hit_rate == 0.0

    def test_history_in_chronological_order(self) -> None:
        tips = [
            _tip(0.6, 2.0, won=True, days_ago=5, tip_id=1),
            _tip(0.6, 2.0, won=False, days_ago=3, tip_id=2),
            _tip(0.6, 2.0, won=True, days_ago=1, tip_id=3),
        ]
        result = run_backtest(tips, starting_bankroll=1000.0, days=10)
        assert len(result.history) == 3
        # daty rosnąco
        assert result.history[0].date < result.history[1].date < result.history[2].date

    def test_filters_by_window(self) -> None:
        tips = [
            _tip(0.6, 2.0, won=True, days_ago=60, tip_id=1),  # poza oknem
            _tip(0.6, 2.0, won=True, days_ago=5, tip_id=2),  # wewnątrz
        ]
        result = run_backtest(tips, starting_bankroll=1000.0, days=30)
        assert result.total_tips == 1

    def test_flat_stake_strategy(self) -> None:
        tips = [_tip(0.6, 2.0, won=True, days_ago=2, tip_id=1)]
        result = run_backtest(
            tips, starting_bankroll=1000.0, use_kelly=False, flat_stake_pct=0.02
        )
        # flat 2% = 20; zysk = 20 * 1 = 20
        assert result.profit == pytest.approx(20.0, abs=1e-2)
