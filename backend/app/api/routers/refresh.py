"""Router `/api/refresh` - wymusza pobranie świeżych kursów."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_odds_providers
from app.db.session import get_db
from app.services.data_ingestion import ingest_fixtures
from app.services.data_sources.base import OddsProvider


router = APIRouter(prefix="/refresh", tags=["refresh"])


@router.post("")
def refresh(
    days_ahead: int = 7,
    db: Session = Depends(get_db),
    providers: list[OddsProvider] = Depends(get_odds_providers),
) -> dict:
    if not providers:
        return {
            "status": "skipped",
            "reason": "Brak skonfigurowanych providerów (sprawdź THE_ODDS_API_KEY).",
            "inserted": 0,
        }
    inserted = ingest_fixtures(db, providers, days_ahead=days_ahead)
    return {"status": "ok", "inserted": inserted, "providers": [p.name for p in providers]}
