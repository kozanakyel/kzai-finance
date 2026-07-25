"""Customer behavioral report bundle (plan 011).

Everything the report needs, read once from the DB and carried as typed core
records. Assembly, narrative, and rendering all happen elsewhere — this module
is pure data. Sections that were never persisted stay ``None`` and are named in
``missing`` (the nullable-stats rule): the report says "not available", it never
substitutes a number.
"""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from core.domain.calibration_record import CalibrationRunRecord
from core.domain.entities import DailyPrice, DailySentiment
from core.domain.evaluation import TrackRecordReport
from core.domain.simulation_record import SimulationRunRecord

REPORT_LANGUAGES = ("en", "tr", "de")


class CustomerReportBundle(BaseModel):
    """One day's report inputs for one symbol — DB rows only, no LLM output."""

    symbol: str
    report_date: date
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    # Latest run per engine track (payload = the full result the chain stored).
    simulation_run: SimulationRunRecord | None = None   # LLM chain track
    engine_run: SimulationRunRecord | None = None       # engine-numeric-v1 track

    # Histories for the pressure/herding and verdict-strip charts (ascending,
    # already reduced to one run per day — latest generated_at wins).
    recent_llm_runs: list[SimulationRunRecord] = Field(default_factory=list)
    recent_engine_runs: list[SimulationRunRecord] = Field(default_factory=list)

    calibration: CalibrationRunRecord | None = None     # latest MET, if any

    prices: list[DailyPrice] = Field(default_factory=list)  # ascending window
    latest_sentiment: DailySentiment | None = None

    llm_track_record: TrackRecordReport | None = None
    engine_track_record: TrackRecordReport | None = None

    missing: list[str] = Field(default_factory=list)
