"""Schematy odpowiedzi dla `/api/backtest`."""
from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel


class BacktestPointOut(BaseModel):
    date: datetime
    bankroll: float
    cumulative_profit: float
    tip_id: int
    won: bool


class BacktestOut(BaseModel):
    starting_bankroll: float
    ending_bankroll: float
    total_tips: int
    won: int
    lost: int
    hit_rate: float
    roi_percent: float
    profit: float
    max_drawdown_percent: float
    history: List[BacktestPointOut]
