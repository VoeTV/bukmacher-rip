"""Konfiguracja loggera - prosty, ustrukturyzowany format dla całej aplikacji."""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_DEFAULT_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def configure_logging(level: str = "INFO", log_file: Path | None = None) -> None:
    """Konfiguruje root logger.

    Args:
        level: poziom logowania (DEBUG/INFO/WARNING/ERROR).
        log_file: opcjonalna ścieżka do pliku logów (rotowany 5x10MB).
    """
    root = logging.getLogger()
    if root.handlers:  # idempotentnie - przy reloadzie uvicorna
        return

    root.setLevel(level.upper())
    formatter = logging.Formatter(_DEFAULT_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    root.addHandler(stream)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Helper - logger z nazwą modułu."""
    return logging.getLogger(name)
