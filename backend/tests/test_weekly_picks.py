"""Testy rankingu picków tygodniowych."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.services.value_bets import TipCandidate
from app.services.weekly_picks import (
    EV_SCALE,
    WEIGHT_EXPECTED_VALUE,
    WEIGHT_KELLY_STAKE,
    WEIGHT_MARKET_CONSENSUS,
    WEIGHT_PROBABILITY,
    market_consensus,
    rank_weekly_picks,
    score_candidate,
)


def _candidate(
    match_id: int,
    selection: str = "HOME",
    probability: float = 0.78,
    odds: float = 1.6,
    stake_pct: float = 0.05,
) -> TipCandidate:
    return TipCandidate(
        match_id=match_id,
        selection=selection,
        probability=probability,
        avg_odds=odds,
        best_odds=odds,
        expected_value=probability * odds - 1.0,
        suggested_stake_pct=stake_pct,
    )


def _snapshot(provider: str, **odds) -> SimpleNamespace:
    return SimpleNamespace(
        provider=provider,
        odds_home=odds.get("home"),
        odds_draw=odds.get("draw"),
        odds_away=odds.get("away"),
        odds_over_2_5=odds.get("over_2_5"),
        odds_under_2_5=odds.get("under_2_5"),
        odds_btts_yes=odds.get("btts_yes"),
        odds_btts_no=odds.get("btts_no"),
    )


def _match(match_id: int, kickoff: datetime, snapshots: list) -> SimpleNamespace:
    return SimpleNamespace(id=match_id, kickoff=kickoff, odds_snapshots=snapshots)


# ------------------ market_consensus ------------------


class TestMarketConsensus:
    def test_no_snapshots_returns_zero(self) -> None:
        consensus, n = market_consensus([], "HOME")
        assert (consensus, n) == (0.0, 0)

    def test_single_bookmaker_returns_neutral(self) -> None:
        # Jeden bukmacher = brak rozjazdu, ale też brak prawdziwego "konsensusu".
        consensus, n = market_consensus([_snapshot("bet365", home=1.5)], "HOME")
        assert n == 1
        assert consensus == pytest.approx(0.5)

    def test_perfect_agreement_gives_1(self) -> None:
        snaps = [_snapshot(f"bk{i}", home=1.50) for i in range(3)]
        consensus, n = market_consensus(snaps, "HOME")
        assert n == 3
        assert consensus == pytest.approx(1.0, abs=1e-6)

    def test_high_variance_lowers_consensus(self) -> None:
        snaps = [
            _snapshot("a", home=1.40),
            _snapshot("b", home=1.50),
            _snapshot("c", home=2.50),  # outlier
        ]
        consensus, n = market_consensus(snaps, "HOME")
        assert n == 3
        assert 0.0 < consensus < 0.85

    def test_ignores_other_markets(self) -> None:
        # OVER_2_5 brak -> liczymy tylko HOME
        snaps = [_snapshot("a", home=1.50), _snapshot("b", home=1.55)]
        consensus_home, n_home = market_consensus(snaps, "HOME")
        consensus_over, n_over = market_consensus(snaps, "OVER_2_5")
        assert n_home == 2
        assert n_over == 0
        assert consensus_home > 0.9


# ------------------ score_candidate ------------------


class TestScoreCandidate:
    def test_composite_in_unit_interval(self) -> None:
        cand = _candidate(1, probability=0.85, odds=1.5)
        snaps = [_snapshot("a", home=1.50), _snapshot("b", home=1.50)]
        breakdown = score_candidate(cand, snaps)
        assert 0.0 <= breakdown.composite <= 1.0
        assert breakdown.n_bookmakers == 2

    def test_higher_probability_yields_higher_score(self) -> None:
        snaps = [_snapshot("a", home=1.50), _snapshot("b", home=1.50)]
        weak = score_candidate(_candidate(1, probability=0.60, odds=1.5), snaps)
        strong = score_candidate(_candidate(1, probability=0.90, odds=1.5), snaps)
        assert strong.composite > weak.composite

    def test_higher_consensus_yields_higher_score(self) -> None:
        cand = _candidate(1, probability=0.80, odds=1.5)
        tight = [_snapshot("a", home=1.50), _snapshot("b", home=1.50)]
        loose = [_snapshot("a", home=1.30), _snapshot("b", home=2.00)]
        s_tight = score_candidate(cand, tight)
        s_loose = score_candidate(cand, loose)
        assert s_tight.composite > s_loose.composite

    def test_weights_sum_to_one(self) -> None:
        total = (
            WEIGHT_PROBABILITY
            + WEIGHT_EXPECTED_VALUE
            + WEIGHT_MARKET_CONSENSUS
            + WEIGHT_KELLY_STAKE
        )
        assert total == pytest.approx(1.0, abs=1e-9)


# ------------------ rank_weekly_picks ------------------


class TestRankWeeklyPicks:
    def test_filters_by_horizon(self) -> None:
        now = datetime(2026, 5, 26, 12, 0, 0)
        cands = [_candidate(1), _candidate(2)]
        matches = {
            1: _match(1, now + timedelta(days=3), [_snapshot("a", home=1.6)]),
            2: _match(2, now + timedelta(days=20), [_snapshot("a", home=1.6)]),
        }
        picks = rank_weekly_picks(cands, matches, horizon_days=7, now=now)
        assert len(picks) == 1
        assert picks[0].candidate.match_id == 1

    def test_filters_by_min_probability(self) -> None:
        now = datetime(2026, 5, 26, 12, 0, 0)
        cands = [
            _candidate(1, probability=0.50, odds=2.5),  # EV=0.25 ale P<0.55
            _candidate(2, probability=0.78, odds=1.6),
        ]
        matches = {
            i: _match(i, now + timedelta(days=2), [_snapshot("a", home=1.6)])
            for i in [1, 2]
        }
        picks = rank_weekly_picks(
            cands, matches, horizon_days=7, min_probability=0.55, now=now
        )
        assert {p.candidate.match_id for p in picks} == {2}

    def test_filters_by_min_ev(self) -> None:
        now = datetime(2026, 5, 26, 12, 0, 0)
        # P=0.78, kurs=1.30 -> EV = 0.014 < 0.03 -> odrzucony
        cands = [
            _candidate(1, probability=0.78, odds=1.30),
            _candidate(2, probability=0.78, odds=1.60),
        ]
        matches = {
            i: _match(i, now + timedelta(days=2), [_snapshot("a", home=1.5)])
            for i in [1, 2]
        }
        picks = rank_weekly_picks(
            cands, matches, horizon_days=7, min_expected_value=0.03, now=now
        )
        assert {p.candidate.match_id for p in picks} == {2}

    def test_filters_by_min_bookmakers(self) -> None:
        now = datetime(2026, 5, 26, 12, 0, 0)
        cands = [_candidate(1), _candidate(2)]
        matches = {
            1: _match(1, now + timedelta(days=2), [_snapshot("a", home=1.6)]),
            2: _match(
                2,
                now + timedelta(days=2),
                [_snapshot("a", home=1.6), _snapshot("b", home=1.6)],
            ),
        }
        picks = rank_weekly_picks(
            cands, matches, horizon_days=7, min_bookmakers=2, now=now
        )
        assert {p.candidate.match_id for p in picks} == {2}

    def test_sorts_by_composite_descending(self) -> None:
        now = datetime(2026, 5, 26, 12, 0, 0)
        cands = [
            _candidate(1, probability=0.78, odds=1.6, stake_pct=0.02),
            _candidate(2, probability=0.92, odds=1.4, stake_pct=0.08),
            _candidate(3, probability=0.85, odds=1.5, stake_pct=0.04),
        ]
        snaps_tight = [_snapshot("a", home=1.5), _snapshot("b", home=1.5)]
        matches = {
            i: _match(i, now + timedelta(days=2), snaps_tight) for i in [1, 2, 3]
        }
        picks = rank_weekly_picks(cands, matches, horizon_days=7, now=now)
        # Match #2 ma najwyższe P i najwyższy stake -> rank 1
        assert picks[0].candidate.match_id == 2
        assert picks[0].rank == 1
        # Wszystkie rankowane od 1 wzwyż w kolejności
        assert [p.rank for p in picks] == list(range(1, len(picks) + 1))
        # Composite monotonicznie maleje
        composites = [p.score.composite for p in picks]
        assert composites == sorted(composites, reverse=True)

    def test_respects_limit(self) -> None:
        now = datetime(2026, 5, 26, 12, 0, 0)
        cands = [_candidate(i, probability=0.78, odds=1.6) for i in range(1, 11)]
        matches = {
            i: _match(i, now + timedelta(days=2), [_snapshot("a", home=1.6)])
            for i in range(1, 11)
        }
        picks = rank_weekly_picks(cands, matches, horizon_days=7, limit=3, now=now)
        assert len(picks) == 3
