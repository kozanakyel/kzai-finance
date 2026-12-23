"""The society exam. The pilots read the 38 people and the task texts as they were on 22 December 2026.

The live folders changed after the pilots, so those texts are kept in `texts/personas-2026-12-22.zip` and
every module here gets a stack that reads them instead of `kzai/app/people/personas`. The modules
themselves are part of the locks and stay as they were.
"""
from __future__ import annotations

import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "texts" / "personas-2026-12-22.zip"
sys.path.insert(0, str(ROOT.parent.parent / "kzai"))

from app.crowd import population

LiveStack = population.JudgementStack


class FrozenStack(LiveStack):
    def __init__(self, population_id: str) -> None:
        with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(FROZEN) as frozen:
            frozen.extractall(folder)
            super().__init__(population_id, Path(folder))


population.JudgementStack = FrozenStack
