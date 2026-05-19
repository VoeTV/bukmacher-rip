"""Entrypoint FastAPI - aplikacja `bukmacher-rip`.

Uruchamianie:
    uvicorn app.main:app --reload
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routers import backtest, health, matches, refresh, tips
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import init_db


logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    """Inicjalizacja przy starcie / cleanup przy zatrzymaniu."""
    settings = get_settings()
    log_dir = Path(__file__).resolve().parent.parent / "logs"
    configure_logging(level="DEBUG" if settings.app_debug else "INFO", log_file=log_dir / "app.log")
    init_db()
    logger.info(
        "bukmacher-rip v%s startuje (env=%s, db=%s)",
        __version__,
        settings.app_env,
        "sqlite" if settings.is_sqlite else "postgres",
    )
    yield
    logger.info("bukmacher-rip kończy pracę")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="bukmacher-rip API",
        description=(
            "Profesjonalna analiza bukmacherska: model ML + value bets + AKO optimizer. "
            "⚠️ Aplikacja edukacyjna - zakłady wiążą się z ryzykiem utraty środków."
        ),
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(tips.router, prefix="/api")
    app.include_router(matches.router, prefix="/api")
    app.include_router(backtest.router, prefix="/api")
    app.include_router(refresh.router, prefix="/api")

    @app.get("/")
    def root() -> dict:
        return {
            "name": "bukmacher-rip",
            "version": __version__,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
