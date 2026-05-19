"""CLI do trenowania modelu prawdopodobieństwa.

Czyta `data/sample_matches.csv` (lub argument --csv), buduje cechy przez
`feature_engineering.features_from_stats`, trenuje `ProbabilityModel`
i zapisuje artefakt do `app/ml/artifacts/model.joblib`.

Uruchomienie:
    python -m app.ml.train
    python -m app.ml.train --csv /sciezka/do/innego.csv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import List

import numpy as np

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.ml.probability_model import FEATURE_NAMES, ProbabilityModel
from app.services.feature_engineering import (
    features_from_stats,
    features_to_array,
    label_from_score,
)


logger = get_logger(__name__)


def _load_csv(csv_path: Path) -> tuple[np.ndarray, List[str]]:
    """Wczytuje CSV i buduje (X, y). Pomija mecze bez wyniku."""
    X_rows: List[np.ndarray] = []
    y: List[str] = []

    with csv_path.open("r", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            home_score = row.get("home_score")
            away_score = row.get("away_score")
            if not home_score or not away_score:
                continue  # mecz nieukończony - tylko do predykcji, nie do treningu
            try:
                hs, as_ = int(home_score), int(away_score)
            except ValueError:
                continue

            features = features_from_stats(row)
            X_rows.append(features_to_array(features))
            y.append(label_from_score(hs, as_))

    if not X_rows:
        raise RuntimeError(f"Brak meczów ze znanym wynikiem w {csv_path}")

    X = np.vstack(X_rows)
    return X, y


def train(csv_path: Path, artifacts_dir: Path) -> ProbabilityModel:
    """Pełny pipeline: wczytaj → trenuj → zapisz."""
    logger.info("Wczytuję dataset: %s", csv_path)
    X, y = _load_csv(csv_path)
    logger.info(
        "Załadowano %d próbek (rozkład: H=%d D=%d A=%d)",
        len(y),
        y.count("HOME"),
        y.count("DRAW"),
        y.count("AWAY"),
    )
    logger.info("Cechy: %s", FEATURE_NAMES)

    model = ProbabilityModel().fit(X, y)
    model.save(artifacts_dir)
    logger.info("Model zapisany do %s/model.joblib", artifacts_dir)

    # Sanity check - prosta predykcja na pierwszej próbce
    sample_features = features_from_stats(
        {
            "home_form_ppg": 2.1,
            "away_form_ppg": 1.0,
            "home_gf_avg": 1.6,
            "home_ga_avg": 0.7,
            "away_gf_avg": 0.9,
            "away_ga_avg": 1.4,
            "h2h_home_wins": 3,
            "h2h_draws": 1,
            "h2h_away_wins": 1,
            "home_injuries": 0,
            "away_injuries": 2,
            "home_rest_days": 5,
            "away_rest_days": 3,
            "importance": 1.5,
        }
    )
    preds = model.predict_all(sample_features)
    logger.info("Sanity check (silny gospodarz): %s", {k: round(v, 3) for k, v in preds.items()})
    return model


def main() -> None:
    configure_logging()
    settings = get_settings()

    parser = argparse.ArgumentParser(description="Trenuje model prawdopodobieństwa.")
    parser.add_argument("--csv", type=Path, default=settings.sample_dataset_path)
    parser.add_argument("--out", type=Path, default=settings.ml_artifacts_dir)
    args = parser.parse_args()

    train(args.csv, args.out)


if __name__ == "__main__":
    main()
