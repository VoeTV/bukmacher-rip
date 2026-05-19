"""Sesja SQLAlchemy + dependency `get_db` dla FastAPI."""
from __future__ import annotations

from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Wspólna klasa bazowa dla wszystkich modeli ORM."""


settings = get_settings()

# `check_same_thread` jest wymagane tylko dla SQLite w wielowątkowym kontekście FastAPI.
_connect_args = {"check_same_thread": False} if settings.is_sqlite else {}

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Iterator[Session]:
    """FastAPI dependency - sesja per-request, zamykana po zakończeniu."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Tworzy tabele jeśli nie istnieją (migracje pominięte dla prostoty)."""
    # noqa: import wewnątrz funkcji, aby uniknąć cyklicznych importów
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
