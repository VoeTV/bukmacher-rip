"""Routery dla typów (`/api/tips`).

Endpointy:
- GET /tips/today              dzisiejsze pewniaki (3-5 typów)
- GET /tips/weekly-ako         kupon AKO na 7-14 dni
- GET /tips/{tip_id}           detale typu z bazy
- GET /tips/all                wszystkie wygenerowane typy (paginacja)
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, Iterable, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_model
from app.core.config import get_settings
from app.db.models import Match, Tip
from app.db.session import get_db
from app.ml.probability_model import ProbabilityModel
from app.schemas.common import ConfidenceLevel, MatchSummary
from app.schemas.tip import (
    CouponLeg,
    CouponOut,
    ScoreBreakdownOut,
    TipDetail,
    TipOut,
    WeeklyTipOut,
)
from app.services.coupon_optimizer import build_daily_singles, build_weekly_ako
from app.services.value_bets import TipCandidate, detect_value_bets
from app.services.weekly_picks import rank_weekly_picks


router = APIRouter(prefix="/tips", tags=["tips"])


# ----------------------- helpers -----------------------


def _generate_candidates(
    db: Session,
    model: ProbabilityModel,
    horizon_hours: int,
) -> tuple[List[TipCandidate], Dict[int, Match]]:
    """Buduje listę value-betów dla nadchodzących meczów.

    Returns:
        (candidates, mapa match_id -> Match) - drugi element używany do
        budowania response (mecz + kursy są potrzebne do `MatchSummary`).
    """
    now = datetime.utcnow()
    until = now + timedelta(hours=horizon_hours)

    stmt = (
        select(Match)
        .where(Match.kickoff >= now, Match.kickoff <= until, Match.finished.is_(False))
        .options(selectinload(Match.odds_snapshots))
        .order_by(Match.kickoff)
    )
    matches = list(db.execute(stmt).scalars())

    all_candidates: List[TipCandidate] = []
    matches_by_id: Dict[int, Match] = {}
    for match in matches:
        candidates = detect_value_bets(match, match.odds_snapshots, model)
        all_candidates.extend(candidates)
        matches_by_id[match.id] = match
    return all_candidates, matches_by_id


def _candidate_to_tip_out(
    candidate: TipCandidate, matches_by_id: Dict[int, Match]
) -> TipOut:
    match = matches_by_id[candidate.match_id]
    return TipOut(
        id=None,
        match=MatchSummary.model_validate(match),
        selection=candidate.selection,
        probability=round(candidate.probability, 4),
        confidence=ConfidenceLevel.from_float(candidate.confidence),
        avg_odds=candidate.avg_odds,
        best_odds=candidate.best_odds,
        expected_value=candidate.expected_value,
        suggested_stake_pct=candidate.suggested_stake_pct,
    )


# ----------------------- endpoints -----------------------


@router.get("/today", response_model=List[TipOut])
def today(
    max_singles: int = Query(5, ge=1, le=20),
    horizon_hours: int = Query(36, ge=1, le=72),
    db: Session = Depends(get_db),
    model: ProbabilityModel = Depends(get_model),
) -> List[TipOut]:
    """Najpewniejsze typy na dziś (next 36h domyślnie)."""
    candidates, matches_by_id = _generate_candidates(db, model, horizon_hours)
    top = build_daily_singles(candidates, max_singles=max_singles)
    return [_candidate_to_tip_out(c, matches_by_id) for c in top]


@router.get("/weekly-ako", response_model=CouponOut)
def weekly_ako(
    horizon_days: int = Query(14, ge=1, le=30),
    min_legs: int = Query(5, ge=2, le=12),
    max_legs: int = Query(8, ge=2, le=12),
    db: Session = Depends(get_db),
    model: ProbabilityModel = Depends(get_model),
) -> CouponOut:
    """Kupon AKO 5-8 zdarzeń z `P(AKO) >= MIN_AKO_PROBABILITY`."""
    settings = get_settings()
    horizon_hours = horizon_days * 24
    candidates, matches_by_id = _generate_candidates(db, model, horizon_hours)
    kickoffs = {mid: m.kickoff for mid, m in matches_by_id.items()}

    coupon = build_weekly_ako(
        candidates,
        kickoffs=kickoffs,
        horizon_days=horizon_days,
        min_legs=min_legs,
        max_legs=max_legs,
    )
    if coupon.is_empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Brak kuponu spełniającego kryteria "
                f"(min_legs={min_legs}, P(AKO)>={settings.min_ako_probability})."
            ),
        )

    legs_out = [
        CouponLeg(
            match=MatchSummary.model_validate(matches_by_id[leg.match_id]),
            selection=leg.selection,
            probability=round(leg.probability, 4),
            best_odds=leg.best_odds,
            expected_value=leg.expected_value,
        )
        for leg in coupon.legs
    ]
    return CouponOut(
        legs=legs_out,
        combined_probability=round(coupon.combined_probability, 4),
        combined_odds=round(coupon.combined_odds, 3),
        expected_value=round(coupon.expected_value, 4),
        suggested_stake_pct=round(coupon.suggested_stake_pct, 4),
        suggested_stake_amount=round(settings.default_bankroll * coupon.suggested_stake_pct, 2),
        horizon_days=horizon_days,
        generated_at=datetime.utcnow(),
    )


@router.get("/weekly-top", response_model=List[WeeklyTipOut])
def weekly_top(
    horizon_days: int = Query(7, ge=1, le=21),
    min_probability: float = Query(0.55, ge=0.0, le=1.0),
    min_expected_value: float = Query(0.03, ge=0.0, le=1.0),
    min_bookmakers: int = Query(1, ge=1, le=20),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    model: ProbabilityModel = Depends(get_model),
) -> List[WeeklyTipOut]:
    """Top N typów na nadchodzący tydzień, posortowanych composite score.

    Score łączy: model probability (0.45) + EV (0.30) + market consensus (0.15)
    + Kelly stake (0.10). Szczegóły w `app/services/weekly_picks.py`.
    """
    horizon_hours = horizon_days * 24
    candidates, matches_by_id = _generate_candidates(db, model, horizon_hours)
    ranked = rank_weekly_picks(
        candidates,
        matches_by_id,
        horizon_days=horizon_days,
        min_probability=min_probability,
        min_expected_value=min_expected_value,
        min_bookmakers=min_bookmakers,
        limit=limit,
    )

    return [
        WeeklyTipOut(
            id=None,
            match=MatchSummary.model_validate(matches_by_id[pick.candidate.match_id]),
            selection=pick.candidate.selection,
            probability=round(pick.candidate.probability, 4),
            confidence=ConfidenceLevel.from_float(pick.candidate.confidence),
            avg_odds=pick.candidate.avg_odds,
            best_odds=pick.candidate.best_odds,
            expected_value=pick.candidate.expected_value,
            suggested_stake_pct=pick.candidate.suggested_stake_pct,
            rank=pick.rank,
            score=ScoreBreakdownOut(
                probability=pick.score.probability,
                expected_value=pick.score.expected_value,
                market_consensus=pick.score.market_consensus,
                kelly_stake=pick.score.kelly_stake,
                n_bookmakers=pick.score.n_bookmakers,
                composite=pick.score.composite,
            ),
        )
        for pick in ranked
    ]


@router.get("/all", response_model=List[TipOut])
def list_persisted(
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[TipOut]:
    """Historia typów zapisanych w DB (najnowsze pierwsze)."""
    stmt = (
        select(Tip)
        .options(selectinload(Tip.match))
        .order_by(Tip.created_at.desc())
        .limit(limit)
    )
    rows = list(db.execute(stmt).scalars())
    return [
        TipOut(
            id=t.id,
            match=MatchSummary.model_validate(t.match),
            selection=t.selection,
            probability=round(t.probability, 4),
            confidence=ConfidenceLevel.from_float(t.confidence),
            avg_odds=t.avg_odds,
            best_odds=t.best_odds,
            expected_value=t.expected_value,
            suggested_stake_pct=t.suggested_stake_pct,
        )
        for t in rows
    ]


@router.get("/{tip_id}", response_model=TipDetail)
def detail(tip_id: int, db: Session = Depends(get_db)) -> TipDetail:
    """Detale zapisanego typu z uzasadnieniem."""
    tip = db.execute(
        select(Tip).options(selectinload(Tip.match)).where(Tip.id == tip_id)
    ).scalar_one_or_none()
    if tip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Typ nie istnieje.")

    return TipDetail(
        id=tip.id,
        match=MatchSummary.model_validate(tip.match),
        selection=tip.selection,
        probability=round(tip.probability, 4),
        confidence=ConfidenceLevel.from_float(tip.confidence),
        avg_odds=tip.avg_odds,
        best_odds=tip.best_odds,
        expected_value=tip.expected_value,
        suggested_stake_pct=tip.suggested_stake_pct,
        rationale=tip.rationale or {},
        created_at=tip.created_at,
        settled=tip.settled,
        won=tip.won,
    )
