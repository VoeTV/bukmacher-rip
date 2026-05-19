"""Ładowanie sample dataset (`data/sample_matches.csv`) do bazy.

Uruchomienie:
    python -m app.db.seed

Idempotentne: pomija mecze, które już istnieją (UniqueConstraint).
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.models import Match, OddsSnapshot
from app.db.session import SessionLocal, init_db


logger = get_logger(__name__)


def _parse_dt(value: str) -> datetime:
    """Parsuje datę w formacie ISO (z lub bez sekund/strefy)."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _to_int(value: str) -> int | None:
    return int(value) if value not in ("", None) else None


def _to_float(value: str) -> float | None:
    return float(value) if value not in ("", None) else None


def seed_from_csv(csv_path: Path) -> int:
    """Ładuje mecze z CSV. Zwraca liczbę wstawionych rekordów."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Brak pliku {csv_path}. Uruchom `python -m app.scripts.generate_sample` "
            "lub wgraj własny dataset."
        )

    init_db()
    inserted = 0
    skipped = 0

    with SessionLocal() as session, csv_path.open("r", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            kickoff = _parse_dt(row["kickoff"])
            home_score = _to_int(row.get("home_score", ""))
            away_score = _to_int(row.get("away_score", ""))

            match = Match(
                sport=row.get("sport", "soccer"),
                league=row["league"],
                home_team=row["home_team"],
                away_team=row["away_team"],
                kickoff=kickoff,
                home_score=home_score,
                away_score=away_score,
                finished=home_score is not None and away_score is not None,
                pre_match_stats={
                    "home_form_ppg": _to_float(row.get("home_form_ppg", "")),
                    "away_form_ppg": _to_float(row.get("away_form_ppg", "")),
                    "home_goals_for_avg": _to_float(row.get("home_goals_for_avg", "")),
                    "home_goals_against_avg": _to_float(row.get("home_goals_against_avg", "")),
                    "away_goals_for_avg": _to_float(row.get("away_goals_for_avg", "")),
                    "away_goals_against_avg": _to_float(row.get("away_goals_against_avg", "")),
                    "h2h_home_wins": _to_int(row.get("h2h_home_wins", "")),
                    "h2h_draws": _to_int(row.get("h2h_draws", "")),
                    "h2h_away_wins": _to_int(row.get("h2h_away_wins", "")),
                    "home_injuries": _to_int(row.get("home_injuries", "")),
                    "away_injuries": _to_int(row.get("away_injuries", "")),
                    "home_rest_days": _to_int(row.get("home_rest_days", "")),
                    "away_rest_days": _to_int(row.get("away_rest_days", "")),
                    "importance": _to_float(row.get("importance", "")),
                },
            )
            try:
                session.add(match)
                session.flush()
            except IntegrityError:
                session.rollback()
                skipped += 1
                continue

            # Dodajemy syntetyczną migawkę kursów (jeśli są w CSV)
            odds_home = _to_float(row.get("odds_home", ""))
            odds_draw = _to_float(row.get("odds_draw", ""))
            odds_away = _to_float(row.get("odds_away", ""))
            if odds_home and odds_draw and odds_away:
                session.add(
                    OddsSnapshot(
                        match_id=match.id,
                        provider=row.get("odds_provider", "synthetic"),
                        market="1X2",
                        odds_home=odds_home,
                        odds_draw=odds_draw,
                        odds_away=odds_away,
                    )
                )
            inserted += 1
        session.commit()

    logger.info("Seed zakończony: wstawiono=%d pominięto(duplikaty)=%d", inserted, skipped)
    return inserted


def main() -> None:
    configure_logging()
    settings = get_settings()
    seed_from_csv(settings.sample_dataset_path)


if __name__ == "__main__":
    main()
