"""
Singleton logger for the application.
"""
from __future__ import annotations

import logging
import sys

_LOGGER: logging.Logger | None = None


def _configure_logger(logger: logging.Logger) -> None:
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.propagate = False


def get_logger(name: str | None = None) -> logging.Logger:
    """Return the singleton logger (optionally with a child name)."""
    global _LOGGER
    if _LOGGER is None:
        _LOGGER = logging.getLogger("kzai-finance")
        _configure_logger(_LOGGER)
    if name:
        child = _LOGGER.getChild(name)
        _configure_logger(child)
        return child
    return _LOGGER
