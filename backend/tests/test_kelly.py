"""Testy Kelly Criterion."""
from __future__ import annotations

import pytest

from app.services.stake_kelly import fractional_kelly, full_kelly, stake_amount


class TestFullKelly:
    def test_no_edge_returns_zero(self) -> None:
        # P=0.5, kurs=2.0 -> edge = 0
        assert full_kelly(0.5, 2.0) == 0.0

    def test_negative_edge_returns_zero(self) -> None:
        # P=0.4, kurs=2.0 -> ujemny EV
        assert full_kelly(0.4, 2.0) == 0.0

    def test_positive_edge(self) -> None:
        # Klasyczny przykład: p=0.6, kurs=2.0 -> f* = (0.6*1 - 0.4)/1 = 0.2
        assert full_kelly(0.6, 2.0) == pytest.approx(0.2, abs=1e-6)

    def test_invalid_odds_returns_zero(self) -> None:
        assert full_kelly(0.6, 1.0) == 0.0
        assert full_kelly(0.6, 0.5) == 0.0

    def test_invalid_probability_returns_zero(self) -> None:
        assert full_kelly(0.0, 2.0) == 0.0
        assert full_kelly(1.0, 2.0) == 0.0


class TestFractionalKelly:
    def test_quarter_kelly(self) -> None:
        # Pełny Kelly = 0.2; ćwierć = 0.05
        assert fractional_kelly(0.6, 2.0, fraction=0.25) == pytest.approx(0.05, abs=1e-6)

    def test_capped_at_max(self) -> None:
        # Ekstremalny edge nie może przekroczyć 10% bankrolla
        result = fractional_kelly(0.99, 5.0, fraction=1.0)
        assert result <= 0.10

    def test_no_edge_returns_zero(self) -> None:
        assert fractional_kelly(0.4, 2.0) == 0.0

    def test_uses_config_fraction_by_default(self) -> None:
        # Z config domyślnie KELLY_FRACTION=0.25.
        result = fractional_kelly(0.6, 2.0)
        assert result == pytest.approx(0.05, abs=1e-6)


class TestStakeAmount:
    def test_zero_when_no_edge(self) -> None:
        assert stake_amount(0.4, 2.0, bankroll=1000.0) == 0.0

    def test_positive_for_value_bet(self) -> None:
        # 1000 * 0.05 = 50
        assert stake_amount(0.6, 2.0, bankroll=1000.0, fraction=0.25) == 50.0
