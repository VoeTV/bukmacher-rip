"""Testy optymalizatora kuponu AKO."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.services.coupon_optimizer import build_daily_singles, build_weekly_ako
from app.services.value_bets import TipCandidate


def _candidate(
    match_id: int,
    selection: str = "HOME",
    probability: float = 0.85,
    odds: float = 1.6,
) -> TipCandidate:
    return TipCandidate(
        match_id=match_id,
        selection=selection,
        probability=probability,
        avg_odds=odds,
        best_odds=odds,
        expected_value=probability * odds - 1.0,
        suggested_stake_pct=0.05,
    )


def _make_kickoffs(ids: list[int], now: datetime) -> dict[int, datetime]:
    return {mid: now + timedelta(days=i + 1) for i, mid in enumerate(ids)}


class TestBuildWeeklyAKO:
    def test_returns_empty_when_too_few_candidates(self) -> None:
        now = datetime.utcnow()
        cand = [_candidate(1)]
        kickoffs = _make_kickoffs([1], now)
        coupon = build_weekly_ako(cand, kickoffs=kickoffs, min_legs=5, now=now)
        assert coupon.is_empty

    def test_dedupe_per_match(self) -> None:
        # Dwa typy na ten sam mecz - tylko najlepszy EV powinien zostać
        now = datetime.utcnow()
        candidates = [
            _candidate(1, selection="HOME", probability=0.80, odds=1.5),  # EV=0.20
            _candidate(1, selection="OVER_2_5", probability=0.85, odds=1.5),  # EV=0.275
        ] + [_candidate(i + 2, probability=0.85, odds=1.5) for i in range(4)]
        kickoffs = _make_kickoffs([1, 2, 3, 4, 5], now)

        coupon = build_weekly_ako(candidates, kickoffs=kickoffs, min_legs=5, now=now)
        match_ids = [leg.match_id for leg in coupon.legs]
        assert len(match_ids) == len(set(match_ids))

    def test_respects_p_ako_threshold(self) -> None:
        # 6 typów po p=0.80 -> P(AKO) = 0.262 < 0.40 (default) -> pusty kupon
        now = datetime.utcnow()
        candidates = [_candidate(i, probability=0.80, odds=1.4) for i in range(1, 7)]
        kickoffs = _make_kickoffs(list(range(1, 7)), now)
        coupon = build_weekly_ako(
            candidates, kickoffs=kickoffs, min_legs=5, max_legs=8, now=now
        )
        # przy max_legs=8 i progu 0.40 - 5 typów po 0.80 = 0.328 < 0.40,
        # więc powinno zwrócić pusty kupon
        assert coupon.is_empty

    def test_builds_valid_coupon(self) -> None:
        # 5 typów po p=0.92 -> P(AKO) = 0.659 > 0.40 -> kupon powstaje
        now = datetime.utcnow()
        candidates = [_candidate(i, probability=0.92, odds=1.3) for i in range(1, 6)]
        kickoffs = _make_kickoffs(list(range(1, 6)), now)
        coupon = build_weekly_ako(
            candidates, kickoffs=kickoffs, min_legs=5, max_legs=8, now=now
        )
        assert not coupon.is_empty
        assert len(coupon.legs) == 5
        assert coupon.combined_probability > 0.40
        assert coupon.combined_odds == pytest.approx(1.3 ** 5, abs=1e-3)

    def test_filters_by_horizon(self) -> None:
        now = datetime(2026, 5, 1, 12, 0, 0)
        # Mecz #1: w terminie, mecze #2-#6: poza horyzontem
        candidates = [_candidate(i, probability=0.92, odds=1.3) for i in range(1, 7)]
        kickoffs = {
            1: now + timedelta(days=2),
            2: now + timedelta(days=20),
            3: now + timedelta(days=21),
            4: now + timedelta(days=22),
            5: now + timedelta(days=23),
            6: now + timedelta(days=24),
        }
        coupon = build_weekly_ako(
            candidates, kickoffs=kickoffs, horizon_days=14, min_legs=5, now=now
        )
        # Tylko 1 mecz w horyzoncie - kupon nie powstanie
        assert coupon.is_empty


class TestBuildDailySingles:
    def test_returns_top_n_sorted(self) -> None:
        candidates = [
            _candidate(1, probability=0.78),
            _candidate(2, probability=0.92),
            _candidate(3, probability=0.85),
        ]
        top = build_daily_singles(candidates, max_singles=2)
        assert len(top) == 2
        assert top[0].probability >= top[1].probability

    def test_dedupes(self) -> None:
        candidates = [
            _candidate(1, selection="HOME", probability=0.80, odds=1.5),
            _candidate(1, selection="OVER_2_5", probability=0.92, odds=1.5),
        ]
        top = build_daily_singles(candidates, max_singles=5)
        assert len(top) == 1
        assert top[0].selection == "OVER_2_5"  # ten z wyższym EV
