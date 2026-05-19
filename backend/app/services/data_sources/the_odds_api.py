"""Adapter dla The Odds API (https://the-odds-api.com).

Darmowy plan: 500 requestów/m-c. Klucz w env `THE_ODDS_API_KEY`.

Pobieramy:
- /v4/sports/{sport}/odds      — kursy 1X2 (h2h), totals, BTTS
- regions: eu/uk/us/au

Mapujemy odpowiedź na `NormalizedFixture` z listą `NormalizedOdds`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.data_sources.base import (
    NormalizedFixture,
    NormalizedOdds,
    OddsProvider,
)


logger = get_logger(__name__)


class TheOddsApiProvider(OddsProvider):
    """Klient REST dla The Odds API."""

    name = "the_odds_api"
    BASE_URL = "https://api.the-odds-api.com/v4"

    def __init__(self, api_key: str | None = None, timeout: float = 10.0) -> None:
        self.api_key = api_key or get_settings().the_odds_api_key
        self.timeout = timeout

    # ------------------------- public API -------------------------

    def fetch_upcoming(
        self,
        sport: str = "soccer",
        regions: str = "eu",
        days_ahead: int = 7,  # noqa: ARG002 - The Odds API zwraca wszystkie nadchodzące
    ) -> List[NormalizedFixture]:
        """Pobiera kursy h2h + totals + BTTS dla nadchodzących meczów."""
        if not self.api_key:
            logger.warning(
                "THE_ODDS_API_KEY nie ustawiony - zwracam pustą listę. "
                "Użyj sample_matches.csv lub uzupełnij klucz w .env."
            )
            return []

        sport_key = self._resolve_sport_key(sport)
        url = f"{self.BASE_URL}/sports/{sport_key}/odds"
        params = {
            "apiKey": self.api_key,
            "regions": regions,
            "markets": "h2h,totals,btts",
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.error("Błąd pobierania z The Odds API: %s", exc)
            return []

        return [self._parse_event(event, sport) for event in data]

    # ------------------------- helpers -------------------------

    @staticmethod
    def _resolve_sport_key(sport: str) -> str:
        """Mapuje nasze klucze na sport_key The Odds API."""
        mapping = {
            "soccer": "soccer",  # ogólny soccer; konkretne ligi też działają
            "football": "americanfootball_nfl",
            "basketball": "basketball_nba",
            "tennis": "tennis_atp",
        }
        return mapping.get(sport, sport)

    def _parse_event(self, event: Dict[str, Any], sport: str) -> NormalizedFixture:
        kickoff = datetime.fromisoformat(event["commence_time"].replace("Z", "+00:00"))
        home_team = event["home_team"]
        away_team = event["away_team"]
        league = event.get("sport_title", "")

        odds_list: List[NormalizedOdds] = []
        for book in event.get("bookmakers", []):
            normalized = NormalizedOdds(provider=book.get("key", "unknown"))
            for market in book.get("markets", []):
                key = market["key"]
                outcomes = {o["name"]: o["price"] for o in market.get("outcomes", [])}
                if key == "h2h":
                    normalized.odds_home = outcomes.get(home_team)
                    normalized.odds_away = outcomes.get(away_team)
                    normalized.odds_draw = outcomes.get("Draw")
                elif key == "totals":
                    # outcomes mają nazwy "Over"/"Under" + point=2.5
                    for outcome in market.get("outcomes", []):
                        if outcome.get("point") == 2.5:
                            if outcome["name"].lower() == "over":
                                normalized.odds_over_2_5 = outcome["price"]
                            elif outcome["name"].lower() == "under":
                                normalized.odds_under_2_5 = outcome["price"]
                elif key == "btts":
                    normalized.odds_btts_yes = outcomes.get("Yes")
                    normalized.odds_btts_no = outcomes.get("No")

            if any(
                v is not None
                for v in [normalized.odds_home, normalized.odds_over_2_5, normalized.odds_btts_yes]
            ):
                odds_list.append(normalized)

        return NormalizedFixture(
            sport=sport,
            league=league,
            home_team=home_team,
            away_team=away_team,
            kickoff=kickoff,
            odds=odds_list,
            external_id=event.get("id"),
        )
