"""Health check + metadata."""
from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings


router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "env": settings.app_env,
        "min_confidence": settings.min_confidence,
        "min_ako_probability": settings.min_ako_probability,
    }
