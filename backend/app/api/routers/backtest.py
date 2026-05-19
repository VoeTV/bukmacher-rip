"""Router `/api/backtest`."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Tip
from app.db.session import get_db
from app.schemas.backtest import BacktestOut, BacktestPointOut
from app.services.backtesting import run_backtest


router = APIRouter(prefix="/backtest", tags=["backtest"])


@router.get("", response_model=BacktestOut)
def backtest(
    days: int = Query(30, ge=7, le=365),
    starting_bankroll: float = Query(None),
    use_kelly: bool = Query(True),
    db: Session = Depends(get_db),
) -> BacktestOut:
    settings = get_settings()
    if starting_bankroll is None:
        starting_bankroll = settings.default_bankroll

    tips = list(db.execute(select(Tip)).scalars())
    result = run_backtest(
        tips=tips,
        starting_bankroll=starting_bankroll,
        days=days,
        use_kelly=use_kelly,
    )
    return BacktestOut(
        starting_bankroll=result.starting_bankroll,
        ending_bankroll=result.ending_bankroll,
        total_tips=result.total_tips,
        won=result.won,
        lost=result.lost,
        hit_rate=result.hit_rate,
        roi_percent=result.roi_percent,
        profit=result.profit,
        max_drawdown_percent=result.max_drawdown_percent,
        history=[
            BacktestPointOut(
                date=p.date,
                bankroll=p.bankroll,
                cumulative_profit=p.cumulative_profit,
                tip_id=p.tip_id,
                won=p.won,
            )
            for p in result.history
        ],
    )
