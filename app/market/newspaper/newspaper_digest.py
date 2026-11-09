"""The paper's section keys, for readers and persona reading maps.

``NEWSPAPER_THEMES`` is every section a reader can meet: the global edition's five and a coin
desk's four (``sections.py``). The six keys of papers stored before 2026-11-09 are all in it
with the same meaning, so old papers and old reading maps stay valid.
"""
from __future__ import annotations

from app.market.newspaper.sections import PAPER_SECTIONS

NEWSPAPER_THEMES: tuple[str, ...] = PAPER_SECTIONS

__all__ = ["NEWSPAPER_THEMES"]
