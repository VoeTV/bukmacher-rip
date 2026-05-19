"""Skrypt cron - odświeża kursy i czyści zaległe typy.

Uruchamiany przez:
- cron systemowy:  `*/90 * * * * cd /app && python -m scripts.refresh_data`
- GitHub Actions schedule (workflow `.github/workflows/refresh.yml`)
- Render Cron Job / Fly.io machines schedule

Co robi:
1. Pobiera świeże kursy ze wszystkich skonfigurowanych providerów.
2. Settle'uje typy dla zakończonych meczów (won = home_score/away_score
   pasuje do selection).
3. Loguje skrót działania.
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from sqlalchemy import select

from app.core.logging import configure_logging, get_logger
from app.db.models import Match, Tip
from app.db.session import SessionLocal, init_db
from app.services.data_ingestion import ingest_fixtures
from app.services.data_sources.base import OddsProvider
from app.services.data_sources.the_odds_api import TheOddsApiProvider


logger = get_logger(__name__)


# Mapa: selection -> funkcja oceniająca, czy typ wygrał na danym wyniku.
_SETTLEMENT_RULES = {
    "HOME": lambda h, a: h > a,
    "DRAW": lambda h, a: h == a,
    "AWAY": lambda h, a: h < a,
    "OVER_2_5": lambda h, a: (h + a) > 2,
    "UNDER_2_5": lambda h, a: (h + a) <= 2,
    "BTTS_YES": lambda h, a: h > 0 and a > 0,
    "BTTS_NO": lambda h, a: h == 0 or a == 0,
}


def settle_pending_tips() -> int:
    """Oznacza typy dla zakończonych meczów jako settled+won/lost. Zwraca liczbę."""
    settled = 0
    with SessionLocal() as db:
        pending = db.execute(
            select(Tip)
            .join(Match)
            .where(
                Tip.settled.is_(False),
                Match.finished.is_(True),
                Match.home_score.is_not(None),
                Match.away_score.is_not(None),
            )
        ).scalars()
        for tip in pending:
            rule = _SETTLEMENT_RULES.get(tip.selection)
            if rule is None:
                logger.warning("Nieznany selection '%s' - pomijam tip %d", tip.selection, tip.id)
                continue
            tip.won = bool(rule(tip.match.home_score, tip.match.away_score))
            tip.settled = True
            settled += 1
        db.commit()
    return settled


def get_providers() -> list[OddsProvider]:
    """Zwraca listę aktywnych providerów (filtrowanych po kluczach)."""
    from app.core.config import get_settings

    settings = get_settings()
    providers: list[OddsProvider] = []
    if settings.the_odds_api_key:
        providers.append(TheOddsApiProvider())
    return providers


def main() -> None:
    configure_logging()
    init_db()
    started = datetime.utcnow()
    providers = get_providers()
    logger.info("refresh_data start (%s) - %d providerów", started.isoformat(), len(providers))

    inserted = 0
    if providers:
        with SessionLocal() as db:
            inserted = ingest_fixtures(db, providers, days_ahead=14)
    else:
        logger.warning("Brak providerów (sprawdź THE_ODDS_API_KEY) - pomijam ingest")

    settled = settle_pending_tips()
    logger.info(
        "refresh_data done: snapshots=%d, settled=%d, czas=%.1fs",
        inserted,
        settled,
        (datetime.utcnow() - started).total_seconds(),
    )


if __name__ == "__main__":
    main()
