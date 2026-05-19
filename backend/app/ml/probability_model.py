"""Hybrydowy model prawdopodobieństwa dla rynków bukmacherskich.

Składa się z dwóch wzajemnie uzupełniających się komponentów:

1. **Klasyfikator 1X2** - `GradientBoostingClassifier` z kalibracją Platta
   (`CalibratedClassifierCV`, sigmoid). Wejście: cechy z `feature_engineering`.
   Wyjście: P(HOME), P(DRAW), P(AWAY).

2. **Model bramkowy Poissona** - estymuje `lambda_home`, `lambda_away` na
   podstawie ataku/obrony drużyn. Z tego liczy:
       P(home_goals = i) * P(away_goals = j)
   po dwuwymiarowej macierzy 0..max_goals i agreguje:
       P(BTTS_YES), P(BTTS_NO), P(OVER_2_5), P(UNDER_2_5).

Łączymy oba modele: dla rynków 1X2 używamy klasyfikatora, dla rynków
bramkowych - Poissona. Klasyfikator jest "miękko" zsynchronizowany z Poissonem
przez wspólne cechy formy i goli.

Powód tej architektury: Poisson świetnie modeluje rozkład bramek (literatura:
Maher 1982, Dixon-Coles 1997), ale słabo radzi sobie z asymetrią remisów -
stąd osobny klasyfikator z kalibracją na wynik 1X2.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence

import joblib
import numpy as np
from scipy.stats import poisson
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler


# Lista cech używanych przez klasyfikator 1X2 (kolejność istotna!).
FEATURE_NAMES: List[str] = [
    "diff_form_ppg",
    "home_form_ppg",
    "away_form_ppg",
    "home_gf_avg",
    "home_ga_avg",
    "away_gf_avg",
    "away_ga_avg",
    "h2h_home_winrate",
    "h2h_away_winrate",
    "h2h_draw_rate",
    "diff_injuries",
    "diff_rest_days",
    "importance",
]

# Etykiety wyniku 1X2 - kolejność musi pasować do `_label_to_index`.
LABELS_1X2: List[str] = ["HOME", "DRAW", "AWAY"]

# Wszystkie obsługiwane rynki / typy.
SELECTIONS: List[str] = [
    "HOME",
    "DRAW",
    "AWAY",
    "OVER_2_5",
    "UNDER_2_5",
    "BTTS_YES",
    "BTTS_NO",
]


def _label_to_index(label: str) -> int:
    """Mapuje 'HOME'/'DRAW'/'AWAY' na 0/1/2."""
    return LABELS_1X2.index(label)


@dataclass
class PoissonParameters:
    """Parametry modelu Poissona.

    Average rate to globalna średnia goli per mecz (baseline). Współczynniki
    `home_attack`/`away_defense` etc. modulują baseline w dół/górę.
    """

    league_home_avg: float = 1.45  # historyczna średnia goli gospodarza w Europie
    league_away_avg: float = 1.15
    max_goals: int = 8  # ucinamy ogon rozkładu

    def expected_goals(
        self,
        home_gf: float,
        home_ga: float,
        away_gf: float,
        away_ga: float,
    ) -> tuple[float, float]:
        """Liczy `lambda_home`, `lambda_away` jako iloczyn ataku i obrony.

        Idea: lambda = baseline * (atak_drużyny / średnia_ataku) *
              (obrona_przeciwnika / średnia_obrony). Dla uproszczenia
              przyjmujemy, że `home_gf`, `away_ga` są już znormalizowane
              do średniej ligowej - co robi feature_engineering.
        """
        lam_home = self.league_home_avg * max(home_gf, 0.1) * max(away_ga, 0.1)
        lam_away = self.league_away_avg * max(away_gf, 0.1) * max(home_ga, 0.1)
        # bezpieczne ograniczenia
        lam_home = float(np.clip(lam_home, 0.15, 5.0))
        lam_away = float(np.clip(lam_away, 0.15, 5.0))
        return lam_home, lam_away

    def market_probabilities(self, lam_home: float, lam_away: float) -> Dict[str, float]:
        """Liczy P(OVER/UNDER 2.5), P(BTTS) z rozkładów Poissona."""
        gh = poisson.pmf(np.arange(self.max_goals + 1), lam_home)
        ga = poisson.pmf(np.arange(self.max_goals + 1), lam_away)
        joint = np.outer(gh, ga)  # joint[i,j] = P(home=i, away=j)

        total = np.add.outer(np.arange(self.max_goals + 1), np.arange(self.max_goals + 1))
        p_over_2_5 = float(joint[total > 2].sum())
        p_under_2_5 = float(joint[total <= 2].sum())

        # BTTS YES = oba > 0
        p_btts_yes = float(joint[1:, 1:].sum())
        p_btts_no = 1.0 - p_btts_yes

        return {
            "OVER_2_5": p_over_2_5,
            "UNDER_2_5": p_under_2_5,
            "BTTS_YES": p_btts_yes,
            "BTTS_NO": p_btts_no,
        }


@dataclass
class ProbabilityModel:
    """Jednolity interfejs do treningu, predykcji i serializacji."""

    classifier: CalibratedClassifierCV | None = None
    scaler: StandardScaler | None = None
    poisson: PoissonParameters = field(default_factory=PoissonParameters)
    trained: bool = False

    # ------------------------- TRENING -------------------------

    def fit(self, X: np.ndarray, y: Sequence[str]) -> "ProbabilityModel":
        """Trenuje klasyfikator 1X2 na zestandaryzowanych cechach.

        Args:
            X: macierz `(n, len(FEATURE_NAMES))` cech.
            y: lista etykiet `'HOME'/'DRAW'/'AWAY'`.

        Returns:
            self - dla łańcuchowania.
        """
        if X.shape[0] < 30:
            raise ValueError(
                f"Zbyt mało próbek do treningu ({X.shape[0]}). "
                "Wymagane min. 30, zalecane 500+."
            )

        y_idx = np.array([_label_to_index(lbl) for lbl in y])
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        base = GradientBoostingClassifier(
            n_estimators=200,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.9,
            random_state=42,
        )
        # Kalibracja Platta - dopasowuje sigmoid na probabilities -> realne %.
        # cv=3 wystarczy przy ~500 próbkach; dla mniejszych zbiorów spada na "prefit" mode.
        cv = 3 if X.shape[0] >= 90 else 2
        self.classifier = CalibratedClassifierCV(base, method="sigmoid", cv=cv)
        self.classifier.fit(X_scaled, y_idx)

        self.trained = True
        return self

    # ------------------------- PREDYKCJA -------------------------

    def predict_1x2(self, features: Dict[str, float]) -> Dict[str, float]:
        """Zwraca P(HOME), P(DRAW), P(AWAY) dla pojedynczego meczu."""
        if not self.trained or self.classifier is None or self.scaler is None:
            raise RuntimeError("Model nie został wytrenowany. Wywołaj fit() lub load().")

        x = np.array([[features.get(name, 0.0) for name in FEATURE_NAMES]])
        x_scaled = self.scaler.transform(x)
        proba = self.classifier.predict_proba(x_scaled)[0]
        return {label: float(proba[i]) for i, label in enumerate(LABELS_1X2)}

    def predict_goals_markets(self, features: Dict[str, float]) -> Dict[str, float]:
        """Liczy P(OVER/UNDER 2.5) i P(BTTS) z modelu Poissona."""
        lam_home, lam_away = self.poisson.expected_goals(
            home_gf=features.get("home_gf_avg", 1.0),
            home_ga=features.get("home_ga_avg", 1.0),
            away_gf=features.get("away_gf_avg", 1.0),
            away_ga=features.get("away_ga_avg", 1.0),
        )
        return self.poisson.market_probabilities(lam_home, lam_away)

    def predict_all(self, features: Dict[str, float]) -> Dict[str, float]:
        """Zwraca słownik z prawdopodobieństwami dla wszystkich rynków `SELECTIONS`."""
        out: Dict[str, float] = {}
        out.update(self.predict_1x2(features))
        out.update(self.predict_goals_markets(features))
        return out

    # ------------------------- I/O -------------------------

    def save(self, directory: Path) -> None:
        """Serializuje model do `directory/model.joblib`."""
        directory.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "classifier": self.classifier,
                "scaler": self.scaler,
                "poisson": self.poisson,
                "feature_names": FEATURE_NAMES,
            },
            directory / "model.joblib",
        )

    @classmethod
    def load(cls, directory: Path) -> "ProbabilityModel":
        """Wczytuje model z `directory/model.joblib`."""
        path = directory / "model.joblib"
        if not path.exists():
            raise FileNotFoundError(
                f"Brak artefaktu {path}. Wytrenuj model: `python -m app.ml.train`."
            )
        bundle = joblib.load(path)
        instance = cls(
            classifier=bundle["classifier"],
            scaler=bundle["scaler"],
            poisson=bundle["poisson"],
            trained=True,
        )
        return instance
