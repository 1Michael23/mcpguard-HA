"""`get_history` against a real recorder (plan §9.4): long-term statistics, bucketing and paging."""

from __future__ import annotations

from datetime import timedelta
import time
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..conftest import Phone, call, connect

pytestmark = pytest.mark.usefixtures("cimd")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock: Any, enable_custom_integrations: Any) -> None:
    """Overrides the conftest fixture: the recorder must start before `hass` is created."""


def _entity(hass: HomeAssistant, eid: str, labels: set[str]) -> None:
    domain, object_id = eid.split(".")
    reg = er.async_get(hass)
    reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    reg.async_update_entity(eid, labels=labels)


@pytest.fixture
async def token(hass: HomeAssistant, guard: MockConfigEntry, client: Any, phone: Phone) -> str:
    _entity(hass, "sensor.power", {"ai_read"})
    hass.states.async_set("sensor.power", "100", {"unit_of_measurement": "W", "state_class": "measurement"})
    _entity(hass, "sensor.secret", set())
    hass.states.async_set("sensor.secret", "1")
    return str((await connect(hass, client, phone))["access_token"])


async def _import_hours(hass: HomeAssistant, hours: int) -> str:
    start = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(hours=hours)
    metadata: Any = {
        "mean_type": StatisticMeanType.ARITHMETIC,
        "has_sum": False,
        "name": None,
        "source": "recorder",
        "statistic_id": "sensor.power",
        "unit_class": None,
        "unit_of_measurement": "W",
    }
    rows: Any = [
        {"start": start + timedelta(hours=i), "mean": float(i), "min": float(i) - 1, "max": float(i) + 1}
        for i in range(hours)
    ]
    async_import_statistics(hass, metadata, rows)
    await async_wait_recording_done(hass)
    return start.isoformat()


async def test_statistics_span_years_and_pages(hass: HomeAssistant, client: Any, token: str) -> None:
    start = await _import_hours(hass, 72)
    got = await call(
        client,
        token,
        "get_history",
        {"entity_ids": ["sensor.power", "sensor.secret"], "start": start, "resolution": "hour"},
    )
    out = got["structuredContent"]
    assert out["not_visible"] == 1  # P5: the unlabelled sensor is only counted
    (series,) = out["series"]
    assert (series["source"], series["resolution"], series["unit"]) == ("statistics", "hour", "W")
    assert series["columns"] == ["t", "mean", "min", "max"]
    assert len(series["rows"]) == 72
    assert series["rows"][0][1:] == [0.0, -1.0, 1.0]

    page = await call(
        client,
        token,
        "get_history",
        {"entity_id": "sensor.power", "start": start, "resolution": "hour", "max_points": 50},
    )
    first = page["structuredContent"]
    assert first["truncated"] is True and len(first["series"][0]["rows"]) == 50
    rest = await call(
        client,
        token,
        "get_history",
        {"entity_id": "sensor.power", "start": first["series"][0]["next_start"], "resolution": "hour"},
    )
    assert len(rest["structuredContent"]["series"][0]["rows"]) == 22

    daily = await call(client, token, "get_history", {"entity_id": "sensor.power", "start": start, "resolution": "day"})
    assert 3 <= len(daily["structuredContent"]["series"][0]["rows"]) <= 4


async def test_bucketed_history_without_statistics(
    hass: HomeAssistant, client: Any, token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R4: bucketed fallback weights means by hold time and carries the last value forward."""
    end = dt_util.utcnow() - timedelta(minutes=1)  # after the fixture's initial state
    start = end - timedelta(hours=3)
    clock = {"ts": start.timestamp()}  # states are stamped with time.time()
    monkeypatch.setattr(time, "time", lambda: clock["ts"])

    def advance(delta: timedelta) -> None:
        clock["ts"] += delta.total_seconds()

    advance(timedelta(minutes=30))
    hass.states.async_set("sensor.power", "10", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    advance(timedelta(hours=1))
    hass.states.async_set("sensor.power", "20", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    advance(timedelta(hours=1))
    hass.states.async_set("sensor.power", "30", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)
    got = await call(
        client,
        token,
        "get_history",
        {"entity_id": "sensor.power", "start": start.isoformat(), "end": end.isoformat(), "resolution": "hour"},
    )
    (series,) = got["structuredContent"]["series"]
    assert series["source"] == "history"
    assert series["columns"] == ["t", "mean", "min", "max"]
    # Each value is held for 30 minutes; buckets without a change carry the last value forward,
    # so the weighted means are 10, (10+20)/2 and (20+30)/2.
    assert [row[1:] for row in series["rows"]] == [
        [10.0, 10.0, 10.0],
        [15.0, 10.0, 20.0],
        [25.0, 20.0, 30.0],
    ]


async def test_queries_are_bounded_by_the_point_budget(
    hass: HomeAssistant, client: Any, token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Finding 3: a long explicit range never loads more than about max_points rows."""
    from homeassistant.components.recorder import history as rh, statistics as rs

    start = await _import_hours(hass, 72)
    seen: dict[str, Any] = {}
    real_stats, real_changes = rs.statistics_during_period, rh.state_changes_during_period

    def stats(hass: HomeAssistant, start_time: Any, end_time: Any, *args: Any) -> Any:
        seen["stats_span"] = end_time - start_time
        return real_stats(hass, start_time, end_time, *args)

    def changes(*args: Any, **kwargs: Any) -> Any:
        seen["raw_limit"] = kwargs.get("limit")
        return real_changes(*args, **kwargs)

    monkeypatch.setattr(rs, "statistics_during_period", stats)
    monkeypatch.setattr(rh, "state_changes_during_period", changes)
    args = {"entity_id": "sensor.power", "start": start, "resolution": "hour", "max_points": 20}
    page = (await call(client, token, "get_history", args))["structuredContent"]
    assert seen["stats_span"] <= timedelta(hours=21)  # not the whole 72 hours
    (series,) = page["series"]
    assert len(series["rows"]) == 20 and page["truncated"] is True
    assert series["next_start"] > series["rows"][-1][0]
    # Sparse data: fewer rows than the budget in the clamped window still pages on to the end.
    late = dt_util.parse_datetime(start) - timedelta(days=60)
    sparse = (await call(client, token, "get_history", {**args, "start": late.isoformat()}))["structuredContent"]
    assert sparse["truncated"] is True and "next_start" in sparse["series"][0]
    raw = {"entity_id": "sensor.power", "hours": 24, "resolution": "raw", "max_points": 10}
    await call(client, token, "get_history", raw)
    assert seen["raw_limit"] == 11


async def test_empty_range_carries_warning(hass: HomeAssistant, client: Any, token: str) -> None:
    got = await call(
        client, token, "get_history", {"entity_id": "sensor.power", "start": "2020-01-01", "end": "2020-01-02"}
    )
    (series,) = got["structuredContent"]["series"]
    assert series["rows"] == []
    assert "warning" in series


async def test_bad_spans_rejected(client: Any, token: str) -> None:
    for args in (
        {"entity_id": "sensor.power", "start": "2026-01-02", "end": "2026-01-01"},
        {"entity_id": "sensor.power", "start": "{{ now() }}"},
        {"entity_id": "sensor.power", "start": "1990-01-01"},
        {"entity_ids": [f"sensor.s{i}" for i in range(11)]},
        {},
    ):
        assert (await call(client, token, "get_history", args))["isError"] is True, args
