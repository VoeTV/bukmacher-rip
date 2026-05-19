"""Konfiguracja aplikacji ładowana ze zmiennych środowiskowych.

Używa pydantic-settings, więc wartości można nadpisać przez .env lub zmienne
systemowe. Wszystkie progi (confidence, P(AKO), Kelly fraction) są tutaj
zcentralizowane, aby ujednolicić zachowanie modułów `services` i routerów API.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Centralna klasa ustawień - jedno źródło prawdy dla całego backendu."""

    model_config = SettingsConfigDict(
        env_file=[PROJECT_ROOT / ".env", BACKEND_ROOT / ".env"],
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- aplikacja ---
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_secret_key: str = "change-me"

    # --- baza danych ---
    database_url: str = f"sqlite:///{BACKEND_ROOT / 'bukmacher.db'}"

    # --- CORS ---
    allowed_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # --- klucze API ---
    the_odds_api_key: str = ""
    api_football_key: str = ""

    # --- progi modelu / kuponów ---
    min_confidence: float = 0.75
    min_ako_probability: float = 0.40
    default_bankroll: float = 1000.0
    kelly_fraction: float = 0.25  # ćwierć-Kelly = bezpieczniej

    # --- ścieżki artefaktów ML ---
    ml_artifacts_dir: Path = BACKEND_ROOT / "app" / "ml" / "artifacts"
    sample_dataset_path: Path = BACKEND_ROOT / "data" / "sample_matches.csv"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        """Pozwala podać CORS jako CSV w env: ALLOWED_ORIGINS=http://a,http://b."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Zwraca singleton ustawień (cache na czas życia procesu)."""
    settings = Settings()
    settings.ml_artifacts_dir.mkdir(parents=True, exist_ok=True)
    return settings
