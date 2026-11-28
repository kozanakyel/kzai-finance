"""Every chart kind's spec, gathered from the family modules: the crowd, the market, the context."""
from __future__ import annotations

import importlib
from functools import lru_cache

from app.charts.spec import ChartSpec
from app.shared.logger import get_logger

logger = get_logger("charts")

FAMILIES = ("app.charts.crowd", "app.charts.market", "app.charts.context")


@lru_cache
def specs() -> dict[str, ChartSpec]:
    found: dict[str, ChartSpec] = {}
    for name in FAMILIES:
        try:
            module = importlib.import_module(name)
        except ImportError as exc:
            logger.warning("chart family %s is not available: %s", name, exc)
            continue
        found.update(getattr(module, "CHARTS", {}))
    return found


def spec_of(kind: str) -> ChartSpec | None:
    return specs().get(kind)
