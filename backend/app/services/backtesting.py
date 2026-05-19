"""Backtesting - hipotetyczny ROI na settled tipach z ostatnich N dni.

Symulator iteruje chronologicznie po typach z `settled=True`, aplikuje
strategię stake'owania (default: ćwierć-Kelly) i liczy bieżący bankroll oraz
metryki: hit rate, ROI, profit, max drawdown.

Wynik (`BacktestResult`) jest serializowalny i bezpośrednio zwracany przez
endpoint `/api/backtest`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Iterable, List

from app.db.models import Tip
from app.services.stake_kelly import fractional_kelly


@dataclass
class BacktestPoint:
    """Pojedynczy punkt w czasie - po jednym tipie."""

    date: datetime
    bankroll: float
    cumulative_profit: float
    tip_id: int
    won: bool


@dataclass
class BacktestResult:
    """Agregat metryk."""

    starting_bankroll: float
    ending_bankroll: float
    total_tips: int
    won: int
    lost: int
    hit_rate: float
    roi_percent: float
    profit: float
    max_drawdown_percent: float
    history: List[BacktestPoint] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "starting_bankroll": round(self.starting_bankroll, 2),
            "ending_bankroll": round(self.ending_bankroll, 2),
            "total_tips": self.total_tips,
            "won": self.won,
            "lost": self.lost,
            "hit_rate": round(self.hit_rate, 4),
            "roi_percent": round(self.roi_percent, 2),
            "profit": round(self.profit, 2),
            "max_drawdown_percent": round(self.max_drawdown_percent, 2),
            "history": [
                {
                    "date": p.date.isoformat(),
                    "bankroll": round(p.bankroll, 2),
                    "cumulative_profit": round(p.cumulative_profit, 2),
                    "tip_id": p.tip_id,
                    "won": p.won,
                }
                for p in self.history
            ],
        }


def run_backtest(
    tips: Iterable[Tip],
    starting_bankroll: float = 1000.0,
    days: int = 30,
    now: datetime | None = None,
    use_kelly: bool = True,
    flat_stake_pct: float = 0.02,
) -> BacktestResult:
    """Symuluje strategię na settled tipach z ostatnich `days` dni.

    Args:
        tips: lista `Tip` (settled=True, won=True/False, created_at w okresie).
        starting_bankroll: bankroll początkowy.
        days: okno czasowe wstecz.
        now: data odniesienia (do testów).
        use_kelly: True = ćwierć-Kelly, False = flat stake.
        flat_stake_pct: udział przy flat stake.
    """
    if now is None:
        now = datetime.utcnow()
    cutoff = now - timedelta(days=days)

    settled = [
        t for t in tips if t.settled and t.won is not None and t.created_at >= cutoff
    ]
    settled.sort(key=lambda t: t.created_at)

    bankroll = starting_bankroll
    peak = starting_bankroll
    max_dd = 0.0
    won_count = 0
    history: List[BacktestPoint] = []

    for tip in settled:
        stake_pct = (
            fractional_kelly(tip.probability, tip.best_odds)
            if use_kelly
            else flat_stake_pct
        )
        stake = bankroll * stake_pct
        if tip.won:
            bankroll += stake * (tip.best_odds - 1.0)
            won_count += 1
        else:
            bankroll -= stake

        peak = max(peak, bankroll)
        dd = (peak - bankroll) / peak * 100 if peak > 0 else 0.0
        max_dd = max(max_dd, dd)

        history.append(
            BacktestPoint(
                date=tip.created_at,
                bankroll=bankroll,
                cumulative_profit=bankroll - starting_bankroll,
                tip_id=tip.id,
                won=bool(tip.won),
            )
        )

    total = len(settled)
    profit = bankroll - starting_bankroll
    return BacktestResult(
        starting_bankroll=starting_bankroll,
        ending_bankroll=bankroll,
        total_tips=total,
        won=won_count,
        lost=total - won_count,
        hit_rate=(won_count / total) if total else 0.0,
        roi_percent=(profit / starting_bankroll * 100) if starting_bankroll > 0 else 0.0,
        profit=profit,
        max_drawdown_percent=max_dd,
        history=history,
    )
