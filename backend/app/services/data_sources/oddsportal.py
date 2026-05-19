"""Stub scrapera OddsPortal (BeautifulSoup).

⚠️ OddsPortal w swoim ToS zabrania automatycznego scrapingu. Ten plik jest
**szablonem** pokazującym JAK podpiąć BS4-based scraper, ale nie zawiera
realnej logiki. Aby go użyć:

1. Zapoznaj się z ToS i lokalnym prawem (RODO, ustawa hazardowa).
2. Rozważ alternatywy: oficjalne API (preferowane), partnerstwa, feedy XML.
3. Jeżeli zdecydujesz się na scraping, dodaj rate limiting, user-agent
   rotation i kontrolę błędów.

Implementacja zwraca pustą listę - aplikacja działa z pozostałymi providerami.
"""
from __future__ import annotations

from typing import List

from app.core.logging import get_logger
from app.services.data_sources.base import NormalizedFixture, OddsProvider


logger = get_logger(__name__)


class OddsPortalProvider(OddsProvider):
    """Placeholder - świadomie pusty z powodów ToS / prawnych."""

    name = "oddsportal"

    def fetch_upcoming(  # noqa: D401 - patrz docstring klasy
        self, sport: str = "soccer", regions: str = "eu", days_ahead: int = 7
    ) -> List[NormalizedFixture]:
        logger.info(
            "OddsPortalProvider jest stubem - patrz docstring modułu oddsportal.py."
        )
        return []
