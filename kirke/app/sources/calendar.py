"""The economic calendar: what US data came out, or comes out, on which day.

Two free sources. FRED's release calendar covers any window, past or coming, but only names the
release (Consumer Price Index, Employment Situation ...). The ForexFactory week file covers only the
current week (Sunday to Saturday, US Eastern), with the time, the expected value and the previous one,
and names Fed speeches and FOMC days that FRED does not list.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from typing import Any

from app.config.settings import settings
from app.evidence.log import Datum
from app.infra import http
from app.sources.cache import DAILY, source
from app.shared.errors import ExternalAPIError, MissingKeyError

FF_WEEK = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
FRED_RELEASES = "https://api.stlouisfed.org/fred/releases/dates"
KEY_RELEASES = {
    "Consumer Price Index": "CPI (inflation)", "Employment Situation": "jobs report (payrolls, unemployment)",
    "Gross Domestic Product": "GDP", "Personal Income and Outlays": "PCE inflation, income and spending",
    "Producer Price Index": "PPI (producer prices)", "Advance Monthly Sales for Retail and Food Services": "retail sales",
    "Job Openings and Labor Turnover Survey": "JOLTS job openings",
    "Unemployment Insurance Weekly Claims Report": "weekly jobless claims",
    "G.17 Industrial Production and Capacity Utilization": "industrial production",
    "Surveys of Consumers": "University of Michigan consumer sentiment",
}


@source(ttl=DAILY)
async def week_events(impact: str = "High", country: str = "USD") -> Datum:
    """This week's events from the ForexFactory week file at or above ``impact`` (High, or Medium for
    both), for one currency, with the time in UTC, the forecast and the previous value."""
    rows = await http.get_json(FF_WEEK)
    if not isinstance(rows, list):
        raise ExternalAPIError("ForexFactory answered without events")
    wanted = {"High"} if impact == "High" else {"High", "Medium"}
    events = []
    for e in rows:
        if e.get("country") != country or e.get("impact") not in wanted:
            continue
        when = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        events.append({"date": when.date().isoformat(), "time_utc": when.strftime("%H:%M"), "event": e.get("title"),
                       "impact": e.get("impact"), "forecast": e.get("forecast") or None, "previous": e.get("previous") or None})
    events.sort(key=lambda e: (e["date"], e["time_utc"]))
    days = sorted(datetime.fromisoformat(e["date"]).astimezone(timezone.utc).date().isoformat() for e in rows if e.get("date"))
    return Datum("ForexFactory calendar (this week)", "https://www.forexfactory.com/calendar", {
        "week": f"{days[0]} to {days[-1]}" if days else None, "country": country, "impact": sorted(wanted),
        "n_events": len(events), "events": events})


@source(ttl=DAILY)
async def us_releases(start: str, end: str) -> Datum:
    """The key US data releases dated from ``start`` to ``end`` (FRED's release calendar)."""
    if not settings.fred_api_key:
        raise MissingKeyError("FRED_API_KEY")
    answer = await http.get_json(FRED_RELEASES, params={
        "api_key": settings.fred_api_key, "file_type": "json", "realtime_start": start, "realtime_end": end,
        "include_release_dates_with_no_data": "true", "limit": 1000, "sort_order": "asc"})
    rows = [{"date": r["date"], "release": r["release_name"], "what": KEY_RELEASES[r["release_name"]]}
            for r in answer.get("release_dates") or [] if r.get("release_name") in KEY_RELEASES and start <= r["date"] <= end]
    return Datum("FRED release calendar", "https://fred.stlouisfed.org/releases/calendar",
                 {"start": start, "end": end, "n_releases": len(rows), "releases": rows})


async def events(start: str, end: str) -> Datum:
    """Every key US release and high-impact US event from ``start`` to ``end``: FRED's release dates for
    any window, ForexFactory's times and forecasts for the days of the current week."""
    released, week = await asyncio.gather(us_releases(start, end), week_events(), return_exceptions=True)
    if isinstance(released, BaseException) and isinstance(week, BaseException):
        raise ExternalAPIError(f"no calendar answered: FRED {released}; ForexFactory {week}")
    data: dict[str, Any] = {"start": start, "end": end, "failed": []}
    if isinstance(released, BaseException):
        data["failed"].append(f"FRED: {type(released).__name__}: {released}"[:200])
        data["releases"] = []
    else:
        data["releases"] = released.data["releases"]
    if isinstance(week, BaseException):
        data["failed"].append(f"ForexFactory: {type(week).__name__}: {week}"[:200])
        data["this_week_events"] = []
    else:
        data["this_week"] = week.data["week"]
        data["this_week_events"] = [e for e in week.data["events"] if start <= e["date"] <= end]
    data["note"] = ("FRED dates cover any window; ForexFactory times, forecasts and Fed events cover only the "
                    f"current week ({data.get('this_week') or 'unknown'}); today is {date.today().isoformat()} UTC")
    return Datum("FRED release calendar and ForexFactory", "https://www.forexfactory.com/calendar", data)
