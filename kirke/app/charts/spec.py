"""How a chart kind is defined: where its data comes from and how it is drawn from that data alone.

Each family module (``app/charts/crowd.py``, ``market.py``, ``context.py``) exports
``CHARTS: dict[str, ChartSpec]``; ``app/charts/catalogue.py`` gathers them and ``draw_chart``
(``app/tools/charts.py``) runs one:

    datum = await spec.load(state, start, end, variant)    # the same source calls the desks made (memoized per run)
    image = spec.draw(datum.data, start, end, variant)      # pure drawing: brand theme, no title, no reading line

The title and the reading line are the writer's and are set around the image by the page, never
drawn into it. ``draw`` must not fetch anything.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Awaitable, Callable

from app.charts.theme import ChartImage
from app.evidence.log import Datum

if TYPE_CHECKING:
    from app.runtime.state import RunState

Loader = Callable[["RunState", date, date, "str | None"], Awaitable[Datum]]
Drawer = Callable[[Any, date, date, "str | None"], ChartImage]


@dataclass(frozen=True)
class ChartSpec:
    kind: str
    load: Loader
    draw: Drawer
    variants: tuple[str, ...] = ()       # allowed values of ``variant``; empty = none
    default_days: int = 60               # the window when the writer names none: this many days up to the run's end
