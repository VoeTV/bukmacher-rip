"""Łączy providerów i zapisuje znormalizowane dane do bazy.

Wywoływany przez:
- endpoint POST /api/refresh
- cron-skrypt scripts/refresh_data.py (co 1-2h)

Idempotentny: dopisuje nowe `OddsSnapshot`, ale nie duplikuje meczów
(UniqueConstraint na (league, home_team, away_team, kickoff)).
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models import Match, OddsSnapshot
from app.services.data_sources.base import NormalizedFixture, OddsProvider


logger = get_logger(__name__)


def ingest_fixtures(db: Session, providers: Iterable[OddsProvider], days_ahead: int = 7) -> int:
    """Pobiera kursy ze wszystkich providerów i zapisuje do DB.

    Returns:
        Liczbę wstawionych snapshotów (nowych meczy + nowych kursów).
    """
    inserted = 0
    for provider in providers:
        try:
            fixtures = provider.fetch_upcoming(days_ahead=days_ahead)
        except Exception as exc:  # provider'y zewnętrzne mogą się sypać
            logger.exception("Provider %s zawiódł: %s", provider.name, exc)
            continue

        for fixture in fixtures:
            inserted += _ingest_single(db, fixture)

    db.commit()
    logger.info("Ingest zakończony: dopisano %d snapshotów", inserted)
    return inserted


def _ingest_single(db: Session, fixture: NormalizedFixture) -> int:
    """Wstawia/aktualizuje pojedynczy mecz + jego kursy."""
    # 1. Mecz - upsert po naturalnym kluczu.
    stmt = select(Match).where(
        Match.league == fixture.league,
        Match.home_team == fixture.home_team,
        Match.away_team == fixture.away_team,
        Match.kickoff == fixture.kickoff,
    )
    match = db.execute(stmt).scalar_one_or_none()
    if match is None:
        match = Match(
            sport=fixture.sport,
            league=fixture.league,
            home_team=fixture.home_team,
            away_team=fixture.away_team,
            kickoff=fixture.kickoff,
            pre_match_stats=fixture.pre_match_stats or {},
        )
        db.add(match)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            return 0

    # 2. Kursy - dopisujemy każdy snapshot (historia kursów).
    inserted = 0
    for odds in fixture.odds:
        snap = OddsSnapshot(
            match_id=match.id,
            provider=odds.provider,
            market=odds.market,
            odds_home=odds.odds_home,
            odds_draw=odds.odds_draw,
            odds_away=odds.odds_away,
            odds_over_2_5=odds.odds_over_2_5,
            odds_under_2_5=odds.odds_under_2_5,
            odds_btts_yes=odds.odds_btts_yes,
            odds_btts_no=odds.odds_btts_no,
            fetched_at=odds.fetched_at or datetime.utcnow(),
        )
        db.add(snap)
        inserted += 1
    return inserted
