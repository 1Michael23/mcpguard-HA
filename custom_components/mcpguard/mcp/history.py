"""History for analysis (plan §9.4): raw state changes, or aggregates over long spans.

Aggregates come from the recorder's long-term statistics when the entity has them (sensors with a
`state_class`, kept indefinitely), otherwise from bucketing raw history (kept for the recorder's
retention, 10 days by default). Bucketed means are time-weighted and the last value carries forward
through buckets without changes. Output is columnar to keep long series small.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
import io
import math
from typing import Any, cast

from homeassistant.core import HomeAssistant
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
# Queries are bounded by the point budget, never by the requested span (a busy sensor over a long
# range would otherwise load every row into memory only to return max_points of them).
LONGEST_MONTH = timedelta(days=31)
RAW_SCAN_MAX = 50_000  # state changes read at most to bucket one page of raw history


def iso(when: datetime) -> str:
    utc = when.astimezone(dt_util.UTC)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ" if utc.microsecond else "%Y-%m-%dT%H:%M:%SZ")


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


async def _raw(
    hass: HomeAssistant, entity_id: str, start: datetime, end: datetime, limit: int
) -> list[tuple[datetime, str]]:
    """State changes (not attribute-only updates) from `start`, oldest first, at most about `limit`."""
    from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

    raw = await get_instance(hass).async_add_executor_job(
        lambda: history.state_changes_during_period(
            hass, start, end, entity_id, no_attributes=True, limit=limit, include_start_time_state=True
        )
    )
    points = [(max(item.last_changed, start), item.state) for item in raw.get(entity_id, [])]
    points.sort(key=lambda p: p[0])
    return points


def cut_partial_bucket(
    points: list[tuple[datetime, str]], start: datetime, width: timedelta, cap: int
) -> tuple[list[tuple[datetime, str]], datetime | None]:
    """If the scan hit `cap`, drop the last bucket (it may be incomplete) and say where to resume.

    A single bucket with more than `cap` changes is kept whole (it is the best available summary).
    """
    if len(points) < cap:
        return points, None
    last = int((points[-1][0] - start) / width)
    if last == 0:
        return points, None
    resume = start + width * last
    return [p for p in points if p[0] < resume], resume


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
    first = None if resolution == "raw" else dt_util.parse_datetime(rows[0][0])
    if first is None or first <= start + PERIODS[resolution] * 2:
        return None
    if source == "statistics":
        return f"long-term statistics start at {rows[0][0]}, later than the requested start"
    return (
        f"recorded states start at {rows[0][0]}, later than the requested start "
        "(the recorder keeps about 10 days by default)"
    )


def _bucket(
    points: list[tuple[datetime, str]], start: datetime, end: datetime, width: timedelta
) -> tuple[list[list[Any]], bool]:
    """Per bucket: time-weighted mean/min/max when every value is numeric, otherwise the last state.

    Raw buckets are aligned to the requested start (long-term statistics align to the calendar
    instead) and labelled with their bucket start. Values are weighted by how long they were held:
    from their own timestamp to the next change, the bucket end, or the end of the range. The last
    value carries forward into later buckets without changes, so the series has no gaps; buckets
    before the first change are unknown and stay empty. A series with mixed numeric and string
    values degrades entirely to states, so a mean is never presented as a state.
    """
    if not points:
        return [], False
    numeric = all(number(value) is not None for _, value in points)
    segments: list[tuple[datetime, datetime, str]] = []
    for i, (when, value) in enumerate(points):
        if when >= end:
            break  # a change at the very end of the range is held for zero time
        until = min(points[i + 1][0], end) if i + 1 < len(points) else end
        if until > when:
            segments.append((when, until, value))
    first = int((points[0][0] - start) / width)
    last = int((end - start) / width)
    if start + width * last >= end:
        last -= 1
    rows: list[list[Any]] = []
    for idx in range(first, last + 1):
        bucket_start = start + width * idx
        bucket_end = min(start + width * (idx + 1), end)
        covered = 0.0
        weighted = 0.0
        low: float | None = None
        high: float | None = None
        last_state: str | None = None
        for seg_from, seg_until, value in segments:
            from_ = max(seg_from, bucket_start)
            until = min(seg_until, bucket_end)
            if until <= from_:
                continue
            duration = (until - from_).total_seconds()
            covered += duration
            last_state = value
            if numeric:
                num = cast(float, number(value))
                weighted += num * duration
                low = num if low is None or num < low else low
                high = num if high is None or num > high else high
        if covered <= 0 or last_state is None:
            continue  # before the first change: no value known, leave the bucket empty
        t = iso(bucket_start)
        if numeric:
            rows.append([t, round(weighted / covered, 4), low, high, None])
        else:
            rows.append([t, None, None, None, None, state_value(last_state)])
    return rows, numeric


async def series(
    hass: HomeAssistant, entity_id: str, start: datetime, end: datetime, resolution: str, budget: int
) -> dict[str, Any]:
    """One entity's series: `columns`, `rows`, and `next_start` when cut at `budget` rows."""
    resume: datetime | None = None  # where the next page starts when the query was bounded early
    if resolution == "raw":
        columns = ["t", "state"]
        rows: list[list[Any]] = [[iso(t), _value(v)] for t, v in await _raw(hass, entity_id, start, end, budget + 1)]
        source = "history"
    else:
        width = PERIODS[resolution]
        step = LONGEST_MONTH if resolution == "month" else width  # statistics months are calendar months
        query_end = min(end, start + step * (budget + 1))
        if query_end < end:
            resume = query_end
        stats = await _statistics(hass, entity_id, start, query_end, resolution)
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
            points, cut = cut_partial_bucket(
                await _raw(hass, entity_id, start, query_end, RAW_SCAN_MAX), start, width, RAW_SCAN_MAX
            )
            resume = cut or resume
            raw_rows, numeric = _bucket(points, start, cut or query_end, width)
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
    elif resume is not None:
        out["next_start"] = iso(resume)
    out["rows"] = rows
    return out


def _value(value: str) -> float | str:
    n = number(value)
    return n if n is not None else state_value(value)


def _csv_cell(value: Any) -> str:
    """Cell text for CSV: strings that begin like a spreadsheet formula get a quoting prefix."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return "" if value is None else str(value)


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
            writer.writerow([s["entity_id"], *(_csv_cell(cells.get(h)) for h in header[1:])])
    return buf.getvalue()
