"""Routery dla meczów (`/api/matches`)."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Match
from app.db.session import get_db
from app.schemas.common import MatchSummary
from app.schemas.match import MatchDetail, OddsOut


router = APIRouter(prefix="/matches", tags=["matches"])


@router.get("", response_model=List[MatchSummary])
def list_matches(
    league: Optional[str] = None,
    upcoming_only: bool = True,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[MatchSummary]:
    stmt = select(Match)
    if league:
        stmt = stmt.where(Match.league == league)
    if upcoming_only:
        stmt = stmt.where(Match.kickoff >= datetime.utcnow())
    stmt = stmt.order_by(Match.kickoff).limit(limit)
    rows = list(db.execute(stmt).scalars())
    return [MatchSummary.model_validate(m) for m in rows]


@router.get("/{match_id}", response_model=MatchDetail)
def get_match(match_id: int, db: Session = Depends(get_db)) -> MatchDetail:
    match = db.execute(
        select(Match)
        .options(selectinload(Match.odds_snapshots))
        .where(Match.id == match_id)
    ).scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mecz nie istnieje.")
    return MatchDetail(
        id=match.id,
        sport=match.sport,
        league=match.league,
        home_team=match.home_team,
        away_team=match.away_team,
        kickoff=match.kickoff,
        finished=match.finished,
        home_score=match.home_score,
        away_score=match.away_score,
        pre_match_stats=match.pre_match_stats or {},
        odds_snapshots=[OddsOut.model_validate(s) for s in match.odds_snapshots],
    )
