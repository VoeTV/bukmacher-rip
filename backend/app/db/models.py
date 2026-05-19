"""Modele ORM: Match, OddsSnapshot, Tip, BankrollEvent.

Schemat zaprojektowany pod jednoczesne wsparcie SQLite (dev) i PostgreSQL (prod)
- używamy wyłącznie typów neutralnych (`Float`, `String`, `DateTime`, `JSON`).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Match(Base):
    """Pojedynczy mecz/event sportowy."""

    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("league", "home_team", "away_team", "kickoff", name="uq_match"),
        Index("ix_matches_kickoff", "kickoff"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sport: Mapped[str] = mapped_column(String(32), default="soccer", nullable=False)
    league: Mapped[str] = mapped_column(String(128), nullable=False)
    home_team: Mapped[str] = mapped_column(String(128), nullable=False)
    away_team: Mapped[str] = mapped_column(String(128), nullable=False)
    kickoff: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # statystyki znane przed meczem (forma, H2H, kontuzje) - zapis JSON dla elastyczności
    pre_match_stats: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # wynik (uzupełniany po zakończeniu)
    home_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    away_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    finished: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    odds_snapshots: Mapped[list["OddsSnapshot"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    tips: Mapped[list["Tip"]] = relationship(back_populates="match", cascade="all, delete-orphan")


class OddsSnapshot(Base):
    """Migawka kursów od jednego bukmachera dla rynku 1X2 / BTTS / OU."""

    __tablename__ = "odds_snapshots"
    __table_args__ = (Index("ix_odds_match_provider", "match_id", "provider"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(64), nullable=False)  # bet365, sts, ...

    market: Mapped[str] = mapped_column(String(32), default="1X2", nullable=False)
    odds_home: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odds_draw: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odds_away: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odds_over_2_5: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odds_under_2_5: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odds_btts_yes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odds_btts_no: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    match: Mapped[Match] = relationship(back_populates="odds_snapshots")


class Tip(Base):
    """Pojedynczy typ wygenerowany przez model.

    `selection` to znormalizowany kod rynku, np. `HOME`, `DRAW`, `AWAY`,
    `OVER_2_5`, `UNDER_2_5`, `BTTS_YES`, `BTTS_NO`.
    """

    __tablename__ = "tips"
    __table_args__ = (
        UniqueConstraint("match_id", "selection", name="uq_tip_match_selection"),
        Index("ix_tips_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id", ondelete="CASCADE"))
    selection: Mapped[str] = mapped_column(String(32), nullable=False)

    probability: Mapped[float] = mapped_column(Float, nullable=False)  # P(model)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)  # zwykle = probability
    avg_odds: Mapped[float] = mapped_column(Float, nullable=False)
    best_odds: Mapped[float] = mapped_column(Float, nullable=False)
    expected_value: Mapped[float] = mapped_column(Float, nullable=False)  # EV = p*odds - 1

    suggested_stake_pct: Mapped[float] = mapped_column(Float, default=0.0)  # % bankrolla
    rationale: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # rezultat - uzupełniany po zakończeniu meczu
    settled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    won: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    match: Mapped[Match] = relationship(back_populates="tips")


class BankrollEvent(Base):
    """Historia stake'ów i settle'ów dla śledzenia ROI."""

    __tablename__ = "bankroll_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tip_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tips.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)  # STAKE / SETTLE
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    balance_after: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
