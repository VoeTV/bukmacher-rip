"""Integracje z dostawcami danych: kursy bukmacherskie i statystyki sportowe.

Wszyscy dostawcy implementują interfejs `OddsProvider` (kursy) lub
`StatsProvider` (statystyki/forma/H2H/kontuzje) z `base.py`. Dzięki temu
aplikacja może łączyć źródła i degradować się z elegancją (jeśli jeden
provider padnie, używa kolejnego).
"""
from app.services.data_sources.base import (  # noqa: F401
    NormalizedFixture,
    NormalizedOdds,
    OddsProvider,
    StatsProvider,
)
