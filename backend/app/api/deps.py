"""Wspólne dependencies FastAPI: model ML, providerzy danych."""
from __future__ import annotations

from functools import lru_cache
from typing import List

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.logging import get_logger
from app.ml.probability_model import ProbabilityModel
from app.ml.train import train as train_model
from app.services.data_sources.base import OddsProvider
from app.services.data_sources.the_odds_api import TheOddsApiProvider


logger = get_logger(__name__)


@lru_cache(maxsize=1)
def get_model() -> ProbabilityModel:
    """Singleton modelu prawdopodobieństwa.

    Strategia ładowania:
    1. Spróbuj wczytać artefakt `model.joblib`.
    2. Jeśli go nie ma - spróbuj wytrenować na sample dataset (auto-bootstrap).
    3. Jeśli to też się nie uda - rzuć 503 z czytelnym komunikatem.
    """
    settings = get_settings()
    try:
        model = ProbabilityModel.load(settings.ml_artifacts_dir)
        logger.info("Załadowano model z %s", settings.ml_artifacts_dir)
        return model
    except FileNotFoundError:
        logger.warning("Brak artefaktu modelu - próba auto-treningu z sample dataset")

    if settings.sample_dataset_path.exists():
        try:
            return train_model(settings.sample_dataset_path, settings.ml_artifacts_dir)
        except Exception as exc:  # pragma: no cover - awaria treningu
            logger.exception("Auto-trening nie powiódł się: %s", exc)

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            "Model nie został wytrenowany. Uruchom: `python -m app.ml.train` "
            "lub załaduj sample dataset: `python -m app.db.seed`."
        ),
    )


def get_odds_providers() -> List[OddsProvider]:
    """Lista aktywnych providerów kursów - filtrowana po dostępności klucza."""
    settings = get_settings()
    providers: List[OddsProvider] = []
    if settings.the_odds_api_key:
        providers.append(TheOddsApiProvider(api_key=settings.the_odds_api_key))
    return providers
