"""Kelly Criterion - sugerowany udział bankrolla na pojedynczy zakład.

Wzór klasyczny dla zakładów decimal:
    f* = (b * p - q) / b
gdzie:
    b = kurs - 1   (zysk netto na 1 jednostce stawki w razie wygranej)
    p = prawdopodobieństwo wygranej (z naszego modelu)
    q = 1 - p

W praktyce stosujemy "fractional Kelly" (mnożnik < 1), żeby ograniczyć
zmienność bankrolla. Domyślnie ćwierć-Kelly (0.25).
"""
from __future__ import annotations

from app.core.config import get_settings


# Górne ograniczenie udziału - nawet pełny Kelly nie przekroczy 10% bankrolla.
# Chroni przed nieprawdziwie wysokimi P i błędami modelu.
_MAX_STAKE_FRACTION = 0.10


def full_kelly(probability: float, odds: float) -> float:
    """Liczy pełny Kelly. Zwraca 0 dla ujemnej EV (nie warto stawiać)."""
    if odds <= 1.0 or probability <= 0.0 or probability >= 1.0:
        return 0.0
    b = odds - 1.0
    q = 1.0 - probability
    edge = b * probability - q
    if edge <= 0:
        return 0.0
    return edge / b


def fractional_kelly(
    probability: float,
    odds: float,
    fraction: float | None = None,
    cap: float = _MAX_STAKE_FRACTION,
) -> float:
    """Zwraca sugerowany udział bankrolla (0.0 - `cap`).

    Args:
        probability: P(wygrana) z modelu.
        odds: kurs decimal.
        fraction: mnożnik Kelly (None = z konfiguracji).
        cap: hard cap na udział (default 10%).
    """
    if fraction is None:
        fraction = get_settings().kelly_fraction
    raw = full_kelly(probability, odds) * fraction
    return float(min(max(raw, 0.0), cap))


def stake_amount(
    probability: float,
    odds: float,
    bankroll: float,
    fraction: float | None = None,
) -> float:
    """Konwertuje udział na konkretną kwotę w walucie bankrolla."""
    return round(bankroll * fractional_kelly(probability, odds, fraction), 2)
