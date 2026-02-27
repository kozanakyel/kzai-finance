"""Structured logger with PydanticFilter — canonical infra logger.

Usage:
    from infra.libs.logger import logger
    logger.info({"message": "Entity created", "entity_id": str(entity.id)})
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class PydanticFilter(logging.Filter):
    """Serialize Pydantic models, dicts, and common scalar types before logging."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, BaseModel):
            record.msg = record.msg.model_dump()
        elif isinstance(record.msg, dict):
            # Already a dict — emit as-is (formatters will call str())
            pass
        return True


def _build_logger(name: str = "juve") -> logging.Logger:
    log = logging.getLogger(name)
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    log.propagate = False

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    log.addHandler(console)

    logs_dir = Path("logs")
    try:
        logs_dir.mkdir(exist_ok=True)
        file_handler = logging.FileHandler(logs_dir / "app.log", encoding="utf-8")
        file_handler.setFormatter(formatter)
        log.addHandler(file_handler)
    except OSError:
        pass  # If we can't write logs dir, stdout is enough

    log.addFilter(PydanticFilter())
    return log


logger = _build_logger("juve")


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a child logger under the 'juve' root."""
    root = _build_logger("juve")
    if name:
        child = root.getChild(name)
        if not child.handlers:
            child.setLevel(logging.INFO)
        return child
    return root
