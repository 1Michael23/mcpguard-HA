"""Tool schemas and handlers (plan §9). M1: the read tools.

Every output is JSON in `structuredContent` plus a short text summary. Names
from HA are untrusted and only ever appear inside JSON fields (§12.3).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import time as _time
from typing import TYPE_CHECKING, Any, cast

import probatio as vol

from homeassistant.core import State
from homeassistant.helpers import area_registry as ar, floor_registry as fr
from homeassistant.util import dt as dt_util

from ..audit import AuditRecord
from ..facts import FactsBuilder
from ..policy.engine import CONTROL, READ, EntityFacts, Profile, Tier, entity_tier, is_visible
from ..policy.schema import profile_tools
from ..readfilter import filter_attributes, sanitize_text, state_value
from ..resolve import TargetError, normalise_entity_ids, reject_templates

if TYPE_CHECKING:
    from ..runtime import Runtime
    from ..store import Connection


class ToolError(Exception):
    """A user-facing tool failure (validation or a fixed-text refusal)."""


READ_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


def tool_result(structured: dict[str, Any], summary: str | None = None, *, is_error: bool = False) -> dict[str, Any]:
    text = summary if summary is not None else json.dumps(structured, default=str, ensure_ascii=False)
    out: dict[str, Any] = {"content": [{"type": "text", "text": text}], "structuredContent": structured}
    if is_error:
        out["isError"] = True
    return out


@dataclass
class ToolContext:
    rt: Runtime
    conn: Connection
    profile: Profile | None
    source_ip: str | None
    _t0: float = 0.0

    async def begin(self, tool: str, args: Any, *, flush: bool = False) -> AuditRecord:
        self._t0 = _time.monotonic()
        return await self.rt.audit.begin(
            AuditRecord(
                connection_id=self.conn.id,
                client=self.conn.client_name,
                profile=self.conn.profile,
                tool=tool,
                args=args,
                source_ip=self.source_ip,
            ),
            flush=flush,
        )

    def finish(self, rec: AuditRecord, **changes: Any) -> None:
        changes.setdefault("duration_ms", round((_time.monotonic() - self._t0) * 1000))
        self.rt.audit.finish(rec, **changes)

    # ---- visibility helpers -------------------------------------------------------

    def visible_states(self, fb: FactsBuilder) -> list[tuple[State, EntityFacts]]:
        assert self.profile is not None and self.rt.policy is not None
        out = []
        for state in self.rt.hass.states.async_all():
            if not fb.usable(state.entity_id):
                continue
            facts = fb.facts(state.entity_id)
            if is_visible(self.rt.policy, self.profile, facts):
                out.append((state, facts))
        return out

    def control_tier(self, facts: EntityFacts) -> Tier:
        assert self.profile is not None and self.rt.policy is not None
        tier, _ = entity_tier(self.rt.policy, self.profile, CONTROL, facts)
        if tier is Tier.ASK and not self.ask_tier:
            return Tier.DENY
        return tier

    @property
    def ask_tier(self) -> bool:
        # Static tokens never get an ask tier (§7.8).
        return bool(self.profile and self.profile.ask_tier and self.conn.kind != "static")


@dataclass(frozen=True)
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict[str, Any]
    validator: vol.Schema
    handler: Callable[[ToolContext, dict[str, Any], AuditRecord], Awaitable[dict[str, Any]]]
    annotations: dict[str, bool]

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {"title": self.title, **self.annotations},
        }

    def validate(self, args: dict[str, Any]) -> dict[str, Any]:
        try:
            return cast(dict[str, Any], self.validator(args))
        except vol.Invalid as err:
            raise ToolError(sanitize_text(str(err), 200)) from err

    async def run(self, ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
        if ctx.profile is None or ctx.rt.policy is None:
            raise ToolError("MCP Guard's policy is invalid; nothing is available.")
        return await self.handler(ctx, args, rec)


def _int_range(low: int, high: int) -> Callable[[Any], int]:
    def validate(value: Any) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise vol.Invalid(f"expected an integer between {low} and {high}")
        return value

    return validate


def _area_name(fb: FactsBuilder, area_id: str | None) -> str | None:
    if not area_id:
        return None
    area = fb.areas.async_get_area(area_id)
    return sanitize_text(area.name) if area else None


def _name(state: State) -> str:
    return sanitize_text(state.name)


# ---- whoami (§9.1) ---------------------------------------------------------------------


async def _whoami(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    rt, profile = ctx.rt, ctx.profile
    assert profile is not None and rt.policy is not None
    fb = FactsBuilder(rt.hass)
    visible = ctx.visible_states(fb)
    allow = ask = 0
    for _, facts in visible:
        tier = ctx.control_tier(facts)
        allow += tier is Tier.ALLOW
        ask += tier is Tier.ASK
    qh = rt.policy.approvals.quiet_hours
    out = {
        "client": ctx.conn.client_name,
        "profile": profile.name,
        "tools": visible_tools(profile),
        "read": {"entities": len(visible), "domains": sorted({f.domain for _, f in visible})},
        "control": {"allow": allow, "ask": ask, "available": False},
        "scripts": [s.entity_id for s in profile.scripts],
        "approvals": {
            "available": ctx.ask_tier and bool(rt.broker.approvers()),
            "expiry_seconds": rt.policy.approvals.expiry_seconds,
            "quiet_hours_now": bool(qh and qh.contains(dt_util.now().time())),
        },
        "limits": {
            "entities_per_call": rt.policy.limits.entities_per_call,
            "control_calls_per_hour": rt.policy.limits.control_calls_per_hour,
        },
        "note": "Control tools are not available in this version of MCP Guard.",
    }
    return tool_result(out)


# ---- list_entities (§9.2) -------------------------------------------------------------


def _match_area(fb: FactsBuilder, query: str) -> str | None:
    if fb.areas.async_get_area(query):
        return query
    q = query.casefold()
    for area in fb.areas.async_list_areas():
        if area.name.casefold() == q:
            return area.id
    return None


async def _list_entities(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    fb = FactsBuilder(ctx.rt.hass)
    area_id = None
    if args.get("area"):
        area_id = _match_area(fb, args["area"])
        if area_id is None:
            return tool_result({"entities": [], "truncated": False})
    query = (args.get("query") or "").casefold()
    rows: list[dict[str, Any]] = []
    for state, facts in ctx.visible_states(fb):
        if args.get("domain") and facts.domain != args["domain"]:
            continue
        if area_id is not None and facts.area_id != area_id:
            continue
        name = _name(state)
        if query and query not in state.entity_id and query not in name.casefold():
            continue
        tier = ctx.control_tier(facts)
        if args["verb"] == CONTROL and tier is Tier.DENY:
            continue
        rows.append(
            {
                "entity_id": state.entity_id,
                "name": name,
                "area": _area_name(fb, facts.area_id),
                "domain": facts.domain,
                "state": state_value(state.state),
                "control": tier.label,
            }
        )
    rows.sort(key=lambda r: str(r["entity_id"]))
    limit = args["limit"]
    return tool_result({"entities": rows[:limit], "truncated": len(rows) > limit})


# ---- get_state (§9.3) ---------------------------------------------------------------------

MAX_GET_STATE_IDS = 20


def _get_state_ids(value: Any) -> list[str]:
    """Validate after §11.2 normalisation so comma strings count post-split."""
    raw = cast(list[str], vol.Schema([str])(value))
    try:
        ids = normalise_entity_ids(raw)
    except TargetError as err:
        raise vol.Invalid(str(err)) from err
    if any(len(eid) > 255 for eid in ids):
        raise vol.Invalid("entity ID must be at most 255 characters")
    if not 1 <= len(ids) <= MAX_GET_STATE_IDS:
        raise vol.Invalid(f"entity_ids must contain between 1 and {MAX_GET_STATE_IDS} entity IDs")
    return ids


async def _get_state(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    try:
        ids = normalise_entity_ids(args["entity_ids"])
    except TargetError as err:
        raise ToolError(str(err)) from err
    if not 1 <= len(ids) <= MAX_GET_STATE_IDS:
        raise ToolError(f"entity_ids must contain between 1 and {MAX_GET_STATE_IDS} entity IDs")
    assert ctx.profile is not None and ctx.rt.policy is not None
    fb = FactsBuilder(ctx.rt.hass)
    states: list[dict[str, Any]] = []
    not_visible = 0
    for eid in ids:
        state = ctx.rt.hass.states.get(eid)
        if state is None or not fb.usable(eid) or not is_visible(ctx.rt.policy, ctx.profile, fb.facts(eid)):
            not_visible += 1  # denied and missing look the same (P5)
            continue
        states.append(
            {
                "entity_id": eid,
                "name": _name(state),
                "state": state_value(state.state),
                "attributes": filter_attributes(state.domain, dict(state.attributes)),
                "last_changed": state.last_changed.isoformat(),
            }
        )
    rec.resolved_entities = [s["entity_id"] for s in states]
    return tool_result({"states": states, "not_visible": not_visible})


# ---- get_history (§9.4) -------------------------------------------------------------------

MAX_POINTS = 200


def _downsample(points: list[tuple[datetime, str]], start: datetime, end: datetime) -> list[dict[str, Any]]:
    if len(points) <= MAX_POINTS:
        return [{"t": t.isoformat(), "state": _num(v)} for t, v in points]
    width = (end - start) / MAX_POINTS
    buckets: dict[int, list[tuple[datetime, str]]] = {}
    for t, v in points:
        idx = min(MAX_POINTS - 1, max(0, int((t - start) / width)))
        buckets.setdefault(idx, []).append((t, v))
    out = []
    for idx in sorted(buckets):
        vals = buckets[idx]
        nums = [n for _, v in vals if isinstance(n := _num(v), float)]
        t = start + width * idx
        if len(nums) == len(vals):
            out.append({"t": t.isoformat(), "state": round(sum(nums) / len(nums), 3)})
        else:
            out.append({"t": t.isoformat(), "state": _num(vals[-1][1])})
    return out


def _num(value: str) -> float | str:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return state_value(value)
    return f if f == f and f not in (float("inf"), float("-inf")) else state_value(value)


async def _get_history(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    try:
        (eid,) = normalise_entity_ids([args["entity_id"]])
    except (TargetError, ValueError) as err:
        raise ToolError("invalid entity_id") from err
    assert ctx.profile is not None and ctx.rt.policy is not None
    hass = ctx.rt.hass
    fb = FactsBuilder(hass)
    if not fb.usable(eid) or not is_visible(ctx.rt.policy, ctx.profile, fb.facts(eid)):
        return tool_result({"entity_id": eid, "points": [], "not_visible": 1})
    if "recorder" not in hass.config.components:
        raise ToolError("History is not available (the recorder is not running).")
    from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

    end = dt_util.utcnow()
    start = end - timedelta(hours=args["hours"])
    raw = await get_instance(hass).async_add_executor_job(
        lambda: history.get_significant_states(
            hass,
            start,
            end,
            [eid],
            None,
            include_start_time_state=True,
            significant_changes_only=True,
            minimal_response=False,
            no_attributes=True,
        )
    )
    points: list[tuple[datetime, str]] = []
    for item in raw.get(eid, []):
        if isinstance(item, State):
            points.append((item.last_changed, item.state))
        elif isinstance(item, dict) and "s" in item:  # compressed / minimal format
            ts = item.get("lu") or item.get("last_updated") or item.get("lc")
            when = datetime.fromtimestamp(ts, dt_util.UTC) if isinstance(ts, (int, float)) else start
            points.append((when, str(item["s"])))
        elif isinstance(item, dict) and "state" in item:
            when = dt_util.parse_datetime(str(item.get("last_changed", ""))) or start
            points.append((when, str(item["state"])))
    rec.resolved_entities = [eid]
    return tool_result({"entity_id": eid, "points": _downsample(points, start, end)})


# ---- list_areas (§9.5) --------------------------------------------------------------------


async def _list_areas(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    hass = ctx.rt.hass
    fb = FactsBuilder(hass)
    counts: dict[str, int] = {}
    for _, facts in ctx.visible_states(fb):
        if facts.area_id:
            counts[facts.area_id] = counts.get(facts.area_id, 0) + 1
    floors = fr.async_get(hass)
    grouped: dict[str | None, list[dict[str, Any]]] = {}
    for area in ar.async_get(hass).async_list_areas():
        if counts.get(area.id):
            grouped.setdefault(area.floor_id, []).append(
                {"area_id": area.id, "name": sanitize_text(area.name), "visible_entities": counts[area.id]}
            )
    out = []
    for floor_id, areas in grouped.items():
        floor = floors.async_get_floor(floor_id) if floor_id else None
        out.append(
            {"name": sanitize_text(floor.name) if floor else None, "areas": sorted(areas, key=lambda a: a["name"])}
        )
    out.sort(key=lambda f: (f["name"] is None, f["name"] or ""))
    return tool_result({"floors": out})


# ---- registry --------------------------------------------------------------------------

_NO_ARGS = vol.Schema({})

TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            name="whoami",
            title="What can I do?",
            description="Your client, profile and permissions in this home. Call this first.",
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            validator=_NO_ARGS,
            handler=_whoami,
            annotations=READ_ANNOTATIONS,
        ),
        Tool(
            name="list_entities",
            title="List entities",
            description=(
                "List Home Assistant entities you may see, with their state and whether you may "
                "control them (allow, ask = needs the owner's approval, deny)."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "domain": {"type": "string", "description": "For example light, climate, sensor"},
                    "area": {"type": "string", "description": "Area name or ID"},
                    "query": {"type": "string", "maxLength": 64, "description": "Matches entity ID or name"},
                    "verb": {"enum": [READ, CONTROL], "default": READ},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 100},
                },
                "additionalProperties": False,
            },
            validator=vol.Schema(
                {
                    vol.Optional("domain"): vol.All(str, vol.Match(r"^[a-z_]{1,64}$")),
                    vol.Optional("area"): vol.All(str, vol.Length(min=1, max=128), reject_templates),
                    vol.Optional("query"): vol.All(str, vol.Length(max=64), reject_templates),
                    vol.Optional("verb", default=READ): vol.In([READ, CONTROL]),
                    vol.Optional("limit", default=100): _int_range(1, 200),
                }
            ),
            handler=_list_entities,
            annotations=READ_ANNOTATIONS,
        ),
        Tool(
            name="get_state",
            title="Get state",
            description=(
                "Current state and selected attributes of up to 20 entities. Entities you may not "
                "see, or that do not exist, are only counted in not_visible."
            ),
            input_schema={
                "type": "object",
                "required": ["entity_ids"],
                "properties": {
                    "entity_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 20}
                },
                "additionalProperties": False,
            },
            validator=vol.Schema({vol.Required("entity_ids"): _get_state_ids}),
            handler=_get_state,
            annotations=READ_ANNOTATIONS,
        ),
        Tool(
            name="get_history",
            title="Get history",
            description="State history of one entity over the last 1-24 hours, up to 200 points.",
            input_schema={
                "type": "object",
                "required": ["entity_id"],
                "properties": {
                    "entity_id": {"type": "string"},
                    "hours": {"type": "integer", "minimum": 1, "maximum": 24, "default": 6},
                },
                "additionalProperties": False,
            },
            validator=vol.Schema(
                {
                    vol.Required("entity_id"): vol.All(str, vol.Length(max=255)),
                    vol.Optional("hours", default=6): _int_range(1, 24),
                }
            ),
            handler=_get_history,
            annotations=READ_ANNOTATIONS,
        ),
        Tool(
            name="list_areas",
            title="List areas",
            description="Floors and areas that contain entities you may see.",
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            validator=_NO_ARGS,
            handler=_list_areas,
            annotations=READ_ANNOTATIONS,
        ),
    )
}


def visible_tools(profile: Profile) -> list[str]:
    """Tools implemented in this version that the profile may use (§9.11)."""
    return sorted(profile_tools(profile) & TOOLS.keys())
