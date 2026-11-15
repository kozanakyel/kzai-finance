"""One logger for the desk: stdout plus logs/desk.log."""
from __future__ import annotations

import logging
import sys
from pathlib import Path


def _build(name: str = "kirke") -> logging.Logger:
    log = logging.getLogger(name)
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    log.propagate = False
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    log.addHandler(console)
    try:
        Path("logs").mkdir(exist_ok=True)
        handler = logging.FileHandler(Path("logs") / "desk.log", encoding="utf-8")
        handler.setFormatter(formatter)
        log.addHandler(handler)
    except OSError:
        pass
    return log


def get_logger(name: str | None = None) -> logging.Logger:
    root = _build()
    return root.getChild(name) if name else root


def ascii_safe(text: object) -> str:
    """Text a Windows console can always print."""
    return str(text).encode("ascii", "replace").decode("ascii")
