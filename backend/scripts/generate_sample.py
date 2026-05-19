"""Generator syntetycznego datasetu meczów do `backend/data/sample_matches.csv`.

Generuje ~600 meczów z 5 lig europejskich (Premier League, La Liga,
Bundesliga, Serie A, Ekstraklasa). Każda drużyna ma deterministyczny
"rating" (atak + obrona), z którego liczymy:
- oczekiwane gole (Poisson) → wynik (jeśli mecz w przeszłości),
- formę (PPG) z ostatnich N meczów,
- statystyki goli for/against,
- bilans H2H,
- kontuzje (rozkład Poissona z λ=1.2),
- kursy bukmacherskie (1/P + marża 5%).

Wywołanie:
    python -m scripts.generate_sample

Skrypt jest deterministyczny (seed=42), więc CI generuje zawsze ten sam
dataset.
"""
from __future__ import annotations

import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List

import numpy as np


SEED = 42
N_MATCHES = 620  # >= 500 zgodnie z wymaganiem
BACKEND_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = BACKEND_ROOT / "data" / "sample_matches.csv"


# --- 5 lig × ~16 drużyn = 80 unikalnych zespołów ---
LEAGUES: Dict[str, List[str]] = {
    "Premier League": [
        "Manchester City", "Liverpool", "Arsenal", "Chelsea", "Tottenham",
        "Manchester United", "Newcastle", "Aston Villa", "Brighton", "West Ham",
        "Everton", "Crystal Palace", "Brentford", "Wolves", "Fulham", "Bournemouth",
    ],
    "La Liga": [
        "Real Madrid", "Barcelona", "Atletico Madrid", "Sevilla", "Real Sociedad",
        "Real Betis", "Villarreal", "Valencia", "Athletic Bilbao", "Osasuna",
        "Celta Vigo", "Getafe", "Mallorca", "Almeria", "Cadiz", "Granada",
    ],
    "Bundesliga": [
        "Bayern Munich", "Bayer Leverkusen", "Borussia Dortmund", "RB Leipzig",
        "Eintracht Frankfurt", "VfB Stuttgart", "Wolfsburg", "Hoffenheim",
        "Freiburg", "Union Berlin", "Werder Bremen", "Augsburg", "Mainz",
        "Heidenheim", "Bochum", "Darmstadt",
    ],
    "Serie A": [
        "Inter Milan", "AC Milan", "Juventus", "Napoli", "AS Roma", "Lazio",
        "Atalanta", "Bologna", "Fiorentina", "Torino", "Genoa", "Monza",
        "Lecce", "Empoli", "Udinese", "Sassuolo",
    ],
    "Ekstraklasa": [
        "Lech Poznan", "Legia Warsaw", "Rakow Czestochowa", "Pogon Szczecin",
        "Jagiellonia Bialystok", "Slask Wroclaw", "Wisla Plock",
        "Cracovia", "Gornik Zabrze", "Warta Poznan", "Stal Mielec",
        "Korona Kielce", "LKS Lodz", "Radomiak Radom", "Ruch Chorzow", "Puszcza",
    ],
}


# Rating per team: atak/obrona względem średniej ligi (1.0 = średnia).
# Generowany losowo z mocnym top-down ordering wewnątrz ligi.
def _build_team_ratings(rng: random.Random) -> Dict[str, Dict[str, float]]:
    ratings = {}
    for league, teams in LEAGUES.items():
        for rank, team in enumerate(teams):
            # Top 3 mają duży edge w ataku; bottom mają słabszą obronę.
            attack = 1.6 - (rank / len(teams)) * 1.0 + rng.uniform(-0.1, 0.1)
            defense = 0.6 + (rank / len(teams)) * 0.9 + rng.uniform(-0.1, 0.1)
            ratings[team] = {
                "league": league,
                "attack": round(attack, 3),
                "defense": round(defense, 3),
            }
    return ratings


def _poisson_score(lam_h: float, lam_a: float, rng: random.Random) -> tuple[int, int]:
    """Dwa niezależne rozkłady Poissona dla bramek."""
    return _poisson_sample(lam_h, rng), _poisson_sample(lam_a, rng)


def _poisson_sample(lam: float, rng: random.Random) -> int:
    """Implementacja samplera Knutha (lekka, bez NumPy w hot loop)."""
    L = math.exp(-lam)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= L:
            return k - 1


def _odds_from_probs(p: float, margin: float = 0.05) -> float:
    """Konwertuje prawdopodobieństwo na kurs decimal z marżą bukmachera."""
    if p <= 0.0:
        return 99.0
    return round(1.0 / (p * (1 + margin)), 2)


def _form_from_ratings(team_attack: float, team_defense: float, rng: random.Random) -> Dict[str, float]:
    """Liczy 'historyczną formę' jako szum wokół ratingu."""
    base_ppg = 0.8 + (team_attack - team_defense) * 0.5
    base_ppg = max(0.4, min(2.7, base_ppg + rng.uniform(-0.15, 0.15)))
    gf = max(0.6, team_attack + rng.uniform(-0.15, 0.15))
    ga = max(0.4, team_defense + rng.uniform(-0.15, 0.15))
    return {"ppg": round(base_ppg, 3), "gf": round(gf, 3), "ga": round(ga, 3)}


def _h2h_distribution(home_attack: float, away_attack: float, rng: random.Random) -> Dict[str, int]:
    """Bilans 5 ostatnich meczów H2H - generowany jako multinomial."""
    edge = (home_attack - away_attack) * 0.5
    p_home = max(0.15, min(0.7, 0.4 + edge))
    p_away = max(0.15, min(0.7, 0.4 - edge))
    p_draw = max(0.05, 1.0 - p_home - p_away)
    total = p_home + p_draw + p_away
    p_home, p_draw, p_away = p_home / total, p_draw / total, p_away / total
    counts = np.random.default_rng(rng.randint(0, 2**31)).multinomial(
        5, [p_home, p_draw, p_away]
    )
    return {
        "h2h_home_wins": int(counts[0]),
        "h2h_draws": int(counts[1]),
        "h2h_away_wins": int(counts[2]),
    }


def generate(output: Path = OUTPUT_PATH, n_matches: int = N_MATCHES) -> Path:
    rng = random.Random(SEED)
    np.random.seed(SEED)
    ratings = _build_team_ratings(rng)
    today = datetime.utcnow().replace(hour=18, minute=0, second=0, microsecond=0)

    output.parent.mkdir(parents=True, exist_ok=True)

    columns = [
        "sport", "league", "home_team", "away_team", "kickoff",
        "home_score", "away_score",
        "home_form_ppg", "away_form_ppg",
        "home_goals_for_avg", "home_goals_against_avg",
        "away_goals_for_avg", "away_goals_against_avg",
        "h2h_home_wins", "h2h_draws", "h2h_away_wins",
        "home_injuries", "away_injuries",
        "home_rest_days", "away_rest_days",
        "importance",
        "odds_home", "odds_draw", "odds_away",
        "odds_provider",
    ]

    rows_written = 0
    used_keys: set[tuple] = set()  # zapobiega duplikatom (UniqueConstraint)
    with output.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(columns)

        attempts = 0
        while rows_written < n_matches and attempts < n_matches * 5:
            attempts += 1
            league = rng.choice(list(LEAGUES.keys()))
            teams = LEAGUES[league]
            home, away = rng.sample(teams, 2)
            # Przedział dat: -180d .. +30d (większość historycznych do treningu)
            offset_days = rng.randint(-180, 30)
            kickoff = today + timedelta(
                days=offset_days, hours=rng.choice([-3, 0, 1, 2])
            )
            key = (league, home, away, kickoff.isoformat())
            if key in used_keys:
                continue
            used_keys.add(key)

            r_home, r_away = ratings[home], ratings[away]
            # lambda zgodnie z modelem Poissona + przewaga gospodarza
            lam_h = max(0.2, 1.45 * r_home["attack"] * r_away["defense"])
            lam_a = max(0.2, 1.15 * r_away["attack"] * r_home["defense"])

            if kickoff < today:
                hs, as_ = _poisson_score(lam_h, lam_a, rng)
                home_score, away_score = str(hs), str(as_)
                finished = True
            else:
                home_score, away_score = "", ""
                finished = False  # noqa: F841 - zachowujemy jawnie

            # Statystyki pre-match (forma, h2h, ...) - z ratingów + szum
            home_form = _form_from_ratings(r_home["attack"], r_home["defense"], rng)
            away_form = _form_from_ratings(r_away["attack"], r_away["defense"], rng)
            h2h = _h2h_distribution(r_home["attack"], r_away["attack"], rng)

            # Kursy: szacujemy P(1X2) z lambda i konwertujemy na kurs.
            #   Aproksymacja: P(home_win) ~ p(lam_h > lam_a + ε); zamiast tego
            #   liczymy prawdopodobieństwa z macierzy joint (jak w Poisson model).
            p_home, p_draw, p_away = _approx_1x2(lam_h, lam_a)

            row = [
                "soccer",
                league,
                home,
                away,
                kickoff.isoformat(timespec="seconds"),
                home_score,
                away_score,
                home_form["ppg"],
                away_form["ppg"],
                home_form["gf"],
                home_form["ga"],
                away_form["gf"],
                away_form["ga"],
                h2h["h2h_home_wins"],
                h2h["h2h_draws"],
                h2h["h2h_away_wins"],
                _poisson_sample(1.2, rng),  # injuries home
                _poisson_sample(1.2, rng),  # injuries away
                rng.randint(2, 8),  # rest days
                rng.randint(2, 8),
                round(rng.uniform(0.7, 1.8), 3),  # importance
                _odds_from_probs(p_home),
                _odds_from_probs(p_draw),
                _odds_from_probs(p_away),
                "synthetic",
            ]
            writer.writerow(row)
            rows_written += 1
    return output


def _approx_1x2(lam_h: float, lam_a: float, max_goals: int = 8) -> tuple[float, float, float]:
    """Liczy P(HOME), P(DRAW), P(AWAY) z dwóch niezależnych Poissonów."""
    from scipy.stats import poisson  # local import - skrypt może działać bez scipy do chwili wywołania

    gh = poisson.pmf(np.arange(max_goals + 1), lam_h)
    ga = poisson.pmf(np.arange(max_goals + 1), lam_a)
    joint = np.outer(gh, ga)
    p_home = float(np.tril(joint, -1).sum())  # home > away
    p_draw = float(np.diag(joint).sum())
    p_away = float(np.triu(joint, 1).sum())
    total = p_home + p_draw + p_away
    return p_home / total, p_draw / total, p_away / total


if __name__ == "__main__":
    path = generate()
    print(f"Zapisano dataset: {path}")
