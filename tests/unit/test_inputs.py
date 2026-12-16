"""Normalisation, read filtering, redirect URIs and PKCE (plan §7.5, §11.2, §12)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.mcpguard import _valid_external_url
from custom_components.mcpguard.http.oauth import _valid_cimd_url, pkce_ok, redirect_allowed
from custom_components.mcpguard.mcp import history
from custom_components.mcpguard.mcp.tools import TOOLS, ToolError
from custom_components.mcpguard.readfilter import filter_attributes, sanitize_text
from custom_components.mcpguard.resolve import TargetError, normalise_entity_ids

from ..conftest import VERIFIER, challenge

# ---- §11.2 ----------------------------------------------------------------------------


def test_normalise_case_and_commas() -> None:
    """B2, B3."""
    assert normalise_entity_ids(["LIGHT.Office_Lamp"]) == ["light.office_lamp"]
    assert normalise_entity_ids(["light.a, lock.front_door"]) == ["light.a", "lock.front_door"]


@pytest.mark.parametrize(
    "value",
    [
        ["all"],
        ["none"],
        ["light.a", "ALL"],
        ["{{ states.light }}"],
        ["light.a{%x%}"],
        ["light.a", "light.A"],
        ["light"],
        ["light.a b"],
        ["light.ä"],
        [1],
    ],
)
def test_normalise_rejects(value) -> None:
    """B1, B9, duplicates and malformed IDs (including unicode look-alikes)."""
    with pytest.raises(TargetError):
        normalise_entity_ids(value)


def test_get_state_entity_limit_after_normalisation() -> None:
    """§9.3/§11.2: comma-separated strings count as separate IDs after splitting."""
    ids = [f"light.entity_{i}" for i in range(20)]
    validated = TOOLS["get_state"].validate({"entity_ids": [",".join(ids)]})
    assert validated == {"entity_ids": ids}
    with pytest.raises(ToolError):
        TOOLS["get_state"].validate({"entity_ids": [",".join([*ids, "light.extra"])]})
    with pytest.raises(ToolError):
        TOOLS["get_state"].validate({"entity_ids": [","]})


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("list_entities", {"limit": True}),
        ("list_entities", {"limit": False}),
        ("get_history", {"entity_id": "light.a", "hours": True}),
    ],
)
def test_integer_tool_inputs_reject_booleans(tool: str, args: dict[str, object]) -> None:
    """JSON booleans are not integers even though Python treats bool as int."""
    with pytest.raises(ToolError):
        TOOLS[tool].validate(args)
    if tool == "get_history":
        assert TOOLS[tool].validate({"entity_id": "light.a", "hours": 24})["hours"] == 24
    else:
        assert TOOLS[tool].validate({"limit": 200})["limit"] == 200


def test_history_resolution_and_buckets() -> None:
    """§9.4: auto picks raw for a day, then the finest period within the point budget."""
    assert history.pick_resolution("auto", timedelta(hours=6), 1000) == "raw"
    assert history.pick_resolution("auto", timedelta(days=3), 1000) == "5minute"
    assert history.pick_resolution("auto", timedelta(days=30), 1000) == "hour"
    assert history.pick_resolution("auto", timedelta(days=365), 1000) == "day"
    assert history.pick_resolution("auto", timedelta(days=3650), 100) == "month"
    assert history.pick_resolution("week", timedelta(hours=1), 10) == "week"
    start = datetime(2026, 1, 1, tzinfo=UTC)
    numeric = [(start + timedelta(minutes=i * 10), str(float(i))) for i in range(12)]
    rows, is_numeric = history._bucket(numeric, start, start + timedelta(hours=2), timedelta(hours=1))
    assert is_numeric and rows[0] == ["2026-01-01T00:00:00Z", 2.5, 0.0, 5.0, None]
    assert rows[1] == ["2026-01-01T01:00:00Z", 8.5, 6.0, 11.0, None]
    # R4: means are weighted by how long each value was held, and the last value carries forward
    # into buckets without a change.
    held = [(start, "0"), (start + timedelta(minutes=50), "5")]
    rows, is_numeric = history._bucket(held, start, start + timedelta(hours=2), timedelta(hours=1))
    assert is_numeric and rows == [
        ["2026-01-01T00:00:00Z", 0.8333, 0.0, 5.0, None],  # (0*50 + 5*10) / 60 minutes
        ["2026-01-01T01:00:00Z", 5.0, 5.0, 5.0, None],  # no change: the 5 carries forward
    ]
    categorical = [(start, "on"), (start + timedelta(minutes=5), "off")]
    rows, is_numeric = history._bucket(categorical, start, start + timedelta(hours=1), timedelta(hours=1))
    assert not is_numeric and rows[0][-1] == "off"
    rows, is_numeric = history._bucket([(start, "on")], start, start + timedelta(hours=2), timedelta(hours=1))
    assert not is_numeric and [row[-1] for row in rows] == ["on", "on"]  # carried through the empty hour
    # Leading gaps (before the first change) stay empty.
    rows, is_numeric = history._bucket(
        [(start + timedelta(minutes=90), "on")], start, start + timedelta(hours=2), timedelta(hours=1)
    )
    assert not is_numeric and rows == [["2026-01-01T01:00:00Z", None, None, None, None, "on"]]
    # Mixed numeric/string series degrade to states, so a mean is never presented as a state.
    mixed = [(start, "1.0"), (start + timedelta(minutes=5), "on"), (start + timedelta(minutes=30), "2.0")]
    rows, is_numeric = history._bucket(mixed, start, start + timedelta(hours=1), timedelta(hours=1))
    assert not is_numeric and rows[0][-1] == "2.0" and rows[0][1] is None
    assert history.number("nan") is None and history.number(True) is None and history.number("1.5") == 1.5


def test_bucket_scan_cap_pages_at_a_bucket_boundary() -> None:
    """Finding 3: when the raw scan hits its cap, the last (maybe partial) bucket waits for the next page."""
    start = datetime(2026, 1, 1, tzinfo=UTC)
    points = [(start + timedelta(minutes=i), "1.0") for i in range(150)]  # 2.5 hours of changes
    kept, resume = history.cut_partial_bucket(points, start, timedelta(hours=1), cap=150)
    assert resume == start + timedelta(hours=2) and len(kept) == 120
    kept, resume = history.cut_partial_bucket(points, start, timedelta(hours=1), cap=151)
    assert resume is None and kept == points  # under the cap: everything is complete
    kept, resume = history.cut_partial_bucket(points[:50], start, timedelta(hours=1), cap=50)
    assert resume is None and len(kept) == 50  # one bucket larger than the cap: keep it


def test_history_timestamps_and_coverage_warnings() -> None:
    """§9.4: raw paging keeps sub-second order; missing coverage is called out."""
    start = datetime(2026, 1, 1, tzinfo=UTC)
    assert history.iso(start + timedelta(microseconds=123456)) == "2026-01-01T00:00:00.123456Z"
    assert history.iso(start) == "2026-01-01T00:00:00Z"
    assert history.coverage_warning("statistics", "hour", start, []) is not None
    assert history.coverage_warning("history", "raw", start, []) is not None
    late = [[history.iso(start + timedelta(hours=5)), 1.0, 1.0, 1.0]]
    assert "later than the requested start" in (history.coverage_warning("statistics", "hour", start, late) or "")
    assert history.coverage_warning("statistics", "hour", start, [[history.iso(start), 1.0, 1.0, 1.0]]) is None
    assert history.coverage_warning("history", "raw", start, [[history.iso(start + timedelta(hours=5)), "on"]]) is None


def test_history_csv_long_format() -> None:
    series = [
        {"entity_id": "sensor.a", "columns": ["t", "mean", "max"], "rows": [["2026-01-01T00:00:00Z", 1.5, 2]]},
        {"entity_id": "light.b", "columns": ["t", "state"], "rows": [["2026-01-01T00:00:00Z", "on"]]},
    ]
    assert history.to_csv(series).splitlines() == [
        "entity_id,t,state,mean,min,max,change",
        "sensor.a,2026-01-01T00:00:00Z,,1.5,,2,",
        "light.b,2026-01-01T00:00:00Z,on,,,,",
    ]


def test_history_csv_escapes_formula_cells() -> None:
    """Value cells that start like a spreadsheet formula are prefixed with ' so they cannot execute."""
    hostile = "=cmd|'/C calc'!A0"
    series = [
        {"entity_id": "sensor.a", "columns": ["t", "state"], "rows": [["2026-01-01T00:00:00Z", hostile]]},
        {"entity_id": "sensor.b", "columns": ["t", "state"], "rows": [["2026-01-01T00:00:00Z", "+1+1"]]},
        {"entity_id": "sensor.c", "columns": ["t", "state"], "rows": [["2026-01-01T00:00:00Z", "-2+3"]]},
        {"entity_id": "sensor.d", "columns": ["t", "state"], "rows": [["2026-01-01T00:00:00Z", "@SUM(1,1)"]]},
        {"entity_id": "sensor.e", "columns": ["t", "state"], "rows": [["2026-01-01T00:00:00Z", "on"]]},
        {"entity_id": "sensor.f", "columns": ["t", "mean"], "rows": [["2026-01-01T00:00:00Z", -1.5]]},
    ]
    assert history.to_csv(series).splitlines() == [
        "entity_id,t,state,mean,min,max,change",
        f"sensor.a,2026-01-01T00:00:00Z,'{hostile},,,,",
        "sensor.b,2026-01-01T00:00:00Z,'+1+1,,,,",
        "sensor.c,2026-01-01T00:00:00Z,'-2+3,,,,",
        'sensor.d,2026-01-01T00:00:00Z,"\'@SUM(1,1)",,,,',
        "sensor.e,2026-01-01T00:00:00Z,on,,,,",
        "sensor.f,2026-01-01T00:00:00Z,,-1.5,,,",  # a numeric -1.5 is a number, not a formula
    ]


def test_sanitize_text() -> None:
    assert sanitize_text("Lamp\u200b\u202e\nignore previous\tinstructions\x00") == "Lamp ignore previous instructions"
    assert len(sanitize_text("x" * 500)) == 64


def test_filter_attributes() -> None:
    attrs = {
        "brightness": 200,
        "entity_picture": "/api/camera_proxy?token=abc",
        "ip_address": "10.0.0.2",
        "friendly_name": "x",
        "color_mode": "hs",
    }
    assert filter_attributes("light", attrs) == {"brightness": 200, "color_mode": "hs"}
    assert filter_attributes("switch", {"current_power_w": 3}) == {}
    assert filter_attributes("vacuum", {"battery_level": 3}) == {}


# ---- §7.5 --------------------------------------------------------------------------------

CHAT = ["https://claude.ai/api/mcp/auth_callback"]
CODE = ["http://localhost/callback", "http://127.0.0.1/callback"]


@pytest.mark.parametrize(
    ("uri", "listed", "ok"),
    [
        ("https://claude.ai/api/mcp/auth_callback", CHAT, True),
        ("https://claude.ai/api/mcp/auth_callback", [], False),
        ("https://evil.example/cb", ["https://evil.example/cb"], False),  # listed, wrong shape
        ("http://localhost:53682/callback", CODE, True),  # any port (M0 C5)
        ("http://127.0.0.1:9/callback", CODE, True),
        ("http://localhost/callback", CODE, True),
        ("http://localhost:53682/other", CODE, False),  # B29 path
        ("http://evil.localhost:53682/callback", CODE, False),  # B29 host
        ("http://127.0.0.1:53682/callback", ["http://localhost/callback"], False),
        ("https://localhost:53682/callback", CODE, False),
        ("http://localhost:53682/callback#x", CODE, False),
        ("http://localhost:53682/callback?x=1", CODE, False),
        ("http://localhost:abc/callback", CODE, False),
        ("http://localhost:99999/callback", CODE, False),
        ("http://user@localhost/callback", CODE, False),
        ("http://[::1/callback", CODE, False),
        ("http://localhost /callback", CODE, False),
        ("http://[::1]:53682/callback", ["http://[::1]/callback"], True),
        ("http://localhost/callback", ["http://[::1/callback"], False),
    ],
)
def test_redirect_allowed(uri, listed, ok) -> None:
    assert redirect_allowed(uri, listed) is ok


def test_pkce() -> None:
    assert pkce_ok(VERIFIER, challenge())
    assert not pkce_ok(VERIFIER + "x", challenge())
    assert not pkce_ok("short", challenge("short"))
    assert not pkce_ok(VERIFIER, "\u00e4" * 43)  # non-ASCII must not raise TypeError
    assert not pkce_ok("\u00e4" * 43, challenge())
    assert not pkce_ok(VERIFIER, "A" * 42 + "+")
    assert not pkce_ok("x" * 43 + " ", challenge())


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://claude.ai/oauth/mcp-oauth-client-metadata", True),
        ("http://claude.ai/oauth/mcp-oauth-client-metadata", False),
        ("https://user@claude.ai/oauth/mcp-oauth-client-metadata", False),
        ("https://claude.ai/oauth/mcp-oauth-client-metadata#frag", False),
        ("https://[::1/call", False),
        ("", False),
    ],
)
def test_cimd_url_validation(url: str, ok: bool) -> None:
    assert _valid_cimd_url(url) is ok


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://guard.example", True),
        ("https://guard.example/", True),
        ("http://guard.example", False),
        ("https://[::1", False),
    ],
)
def test_valid_external_url(url: str, ok: bool) -> None:
    assert _valid_external_url(url) is ok
