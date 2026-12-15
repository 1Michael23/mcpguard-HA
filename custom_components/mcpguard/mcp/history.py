"""History for analysis (plan §9.4): raw state changes, or aggregates over long spans.

Aggregates come from the recorder's long-term statistics when the entity has them (sensors with a
`state_class`, kept indefinitely), otherwise from bucketing raw history (kept for the recorder's
retention, 10 days by default). Output is columnar to keep long series small.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
import io
import math
from typing import Any, cast

from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util

from ..readfilter import state_value

PERIODS: dict[str, timedelta] = {
    "5minute": timedelta(minutes=5),
    "hour": timedelta(hours=1),
    "day": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=30),  # bucket width for raw history; statistics use calendar months
}
RESOLUTIONS = ("auto", "raw", *PERIODS)
STAT_COLUMNS = ("mean", "min", "max", "change")


def iso(when: datetime) -> str:
    utc = when.astimezone(dt_util.UTC)
    if utc.microsecond:
        return utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return round(f, 4) if math.isfinite(f) else None


def finest_period(span: timedelta, budget: int) -> str:
    for name, width in PERIODS.items():
        if span / width <= budget:
            return name
    return "month"


def pick_resolution(requested: str, span: timedelta, budget: int) -> str:
    """`auto`: raw changes for a day or less, else the finest period that fits the point budget."""
    if requested != "auto":
        return requested
    return "raw" if span <= timedelta(hours=24) else finest_period(span, budget)


async def _raw(hass: HomeAssistant, entity_id: str, start: datetime, end: datetime) -> list[tuple[datetime, str]]:
    from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

    raw = await get_instance(hass).async_add_executor_job(
        lambda: history.get_significant_states(
            hass,
            start,
            end,
            [entity_id],
            None,
            include_start_time_state=True,
            significant_changes_only=True,
            minimal_response=False,
            no_attributes=True,
        )
    )
    points: list[tuple[datetime, str]] = []
    for item in raw.get(entity_id, []):
        if isinstance(item, State):
            points.append((max(item.last_changed, start), item.state))
        elif isinstance(item, dict) and "s" in item:  # compressed format
            ts = item.get("lu") or item.get("lc")
            when = datetime.fromtimestamp(ts, dt_util.UTC) if isinstance(ts, (int, float)) else start
            points.append((max(when, start), str(item["s"])))
        elif isinstance(item, dict) and "state" in item:
            when = dt_util.parse_datetime(str(item.get("last_changed", ""))) or start
            points.append((max(when, start), str(item["state"])))
    return points


async def _statistics(
    hass: HomeAssistant, entity_id: str, start: datetime, end: datetime, period: str
) -> list[dict[str, Any]]:
    from homeassistant.components.recorder import get_instance, statistics  # noqa: PLC0415

    result = await get_instance(hass).async_add_executor_job(
        lambda: statistics.statistics_during_period(
            hass,
            start,
            end,
            {entity_id},
            cast(Any, period),  # one of PERIODS, validated by the tool schema
            None,
            cast(Any, set(STAT_COLUMNS)),
        )
    )
    return [dict(row) for row in result.get(entity_id, [])]


def coverage_warning(source: str, resolution: str, start: datetime, rows: list[list[Any]]) -> str | None:
    """Say when the rows do not cover the requested range, so absence is not read as 'no change'."""
    if not rows:
        if source == "statistics":
            return "no data in this range: long-term statistics do not cover it"
        return (
            "no recorded states in this range: the recorder keeps about 10 days of history by default, "
            "and long-term statistics exist only for entities that record them"
        )
    if resolution == "raw":
        return None
    first = dt_util.parse_datetime(rows[0][0])
    if first is None:
        return None
    width = PERIODS[resolution]
    if first > start + width * 2:
        if source == "statistics":
            return f"long-term statistics start at {rows[0][0]}, later than the requested start"
        return (
            f"recorded states start at {rows[0][0]}, later than the requested start "
            "(the recorder keeps about 10 days by default)"
        )
    return None


def _bucket(points: list[tuple[datetime, str]], start: datetime, width: timedelta) -> tuple[list[list[Any]], bool]:
    """Per bucket: mean/min/max when every value is numeric, otherwise the last state.

    Raw buckets are aligned to the requested start (long-term statistics align to the calendar
    instead) and labelled with their bucket start. A series with mixed numeric and string values
    degrades entirely to states, so a mean is never presented as a state.
    """
    buckets: dict[int, list[str]] = {}
    for when, value in points:
        buckets.setdefault(int((when - start) / width), []).append(value)
    numeric = bool(points) and all(number(value) is not None for _, value in points)
    rows: list[list[Any]] = []
    for idx in sorted(buckets):
        values = buckets[idx]
        t = iso(start + width * idx)
        if numeric:
            nums = [cast(float, number(v)) for v in values]
            rows.append([t, round(sum(nums) / len(nums), 4), min(nums), max(nums), None])
        else:
            rows.append([t, None, None, None, None, state_value(values[-1])])
    return rows, numeric


async def series(
    hass: HomeAssistant, entity_id: str, start: datetime, end: datetime, resolution: str, budget: int
) -> dict[str, Any]:
    """One entity's series: `columns`, `rows`, and `next_start` when cut at `budget` rows."""
    if resolution == "raw":
        columns = ["t", "state"]
        rows: list[list[Any]] = [[iso(t), _value(v)] for t, v in await _raw(hass, entity_id, start, end)]
        source = "history"
    else:
        stats = await _statistics(hass, entity_id, start, end, resolution)
        if stats:
            source = "statistics"
            present = [c for c in STAT_COLUMNS if any(row.get(c) is not None for row in stats)]
            columns = ["t", *present]
            rows = [
                [iso(datetime.fromtimestamp(row["start"], dt_util.UTC)), *(number(row.get(c)) for c in present)]
                for row in stats
            ]
        else:
            source = "history"
            raw_rows, numeric = _bucket(await _raw(hass, entity_id, start, end), start, PERIODS[resolution])
            if numeric:
                columns = ["t", "mean", "min", "max"]
                rows = [row[:4] for row in raw_rows]
            else:
                columns = ["t", "state"]
                rows = [[row[0], row[5]] for row in raw_rows]
    out: dict[str, Any] = {"entity_id": entity_id, "source": source, "columns": columns}
    if warning := coverage_warning(source, resolution, start, rows):
        out["warning"] = warning
    if len(rows) > budget:
        out["next_start"] = rows[budget][0]
        rows = rows[:budget]
    out["rows"] = rows
    return out


def _value(value: str) -> float | str:
    n = number(value)
    return n if n is not None else state_value(value)


def to_csv(all_series: list[dict[str, Any]]) -> str:
    """Long format, one header for every entity: entity_id,t,state,mean,min,max,change."""
    header = ["entity_id", "t", "state", *STAT_COLUMNS]
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for s in all_series:
        cols = s["columns"]
        for row in s["rows"]:
            cells = dict(zip(cols, row, strict=True))
            writer.writerow([s["entity_id"], *("" if cells.get(h) is None else cells[h] for h in header[1:])])
    return buf.getvalue()
