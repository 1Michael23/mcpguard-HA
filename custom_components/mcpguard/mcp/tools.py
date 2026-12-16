"""Tool schemas and handlers (plan §9). M1: the read tools.

Every output is JSON in `structuredContent` plus a short text summary. Names
from HA are untrusted and only ever appear inside JSON fields (§12.3).
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import hashlib
import json
import logging
import math
import time as _time
from typing import TYPE_CHECKING, Any, cast

import probatio as vol

from homeassistant.core import Context, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, floor_registry as fr
from homeassistant.util import dt as dt_util

from ..access import unlocked_until
from ..audit import AuditRecord
from ..const import CONF_SYSTEM_USER, TEXT
from ..facts import FactsBuilder
from ..policy.engine import CONTROL, READ, EntityFacts, Profile, Tier, entity_tier, evaluate, is_visible
from ..policy.schema import profile_tools
from ..readfilter import filter_attributes, sanitize_text, state_value
from ..resolve import (
    TARGET_KEYS,
    TargetError,
    fingerprint,
    normalise_entity_ids,
    normalise_registry_ids,
    reject_templates,
    resolve_target,
)
from . import history

if TYPE_CHECKING:
    from ..runtime import Runtime
    from ..store import Connection


_LOGGER = logging.getLogger(__name__)


class ToolError(Exception):
    """A user-facing tool failure (validation or a fixed-text refusal)."""


READ_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
WRITE_ANNOTATIONS = {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False}


def tool_result(structured: dict[str, Any], summary: str | None = None, *, is_error: bool = False) -> dict[str, Any]:
    text = summary if summary is not None else json.dumps(structured, default=str, ensure_ascii=False)
    out: dict[str, Any] = {"content": [{"type": "text", "text": text}], "structuredContent": structured}
    return {**out, "isError": True} if is_error else out


@dataclass
class ToolContext:
    rt: Runtime
    conn: Connection
    profile: Profile | None
    source_ip: str | None
    _t0: float = 0.0
    # §10.8: a locked connection reaches only AI anytime entities; `lock_blocked` records that the
    # lock (not policy) hid or denied something, which is what may send an unlock prompt.
    locked: bool = False
    quiet: bool = False
    lock_blocked: bool = False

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

    def sees(self, facts: EntityFacts) -> bool:
        """Whether this call may see the entity: policy, then the lock (§12.1, §10.8)."""
        assert self.profile is not None and self.rt.policy is not None
        if not is_visible(self.rt.policy, self.profile, facts):
            return False
        if self.locked and not is_visible(self.rt.policy, self.profile, facts, locked=True):
            self.lock_blocked = True
            return False
        return True

    def visible_states(self, fb: FactsBuilder) -> list[tuple[State, EntityFacts]]:
        out = []
        for state in self.rt.hass.states.async_all():
            if fb.usable(state.entity_id) and self.sees(facts := fb.facts(state.entity_id)):
                out.append((state, facts))
        return out

    def control_tier(self, facts: EntityFacts) -> Tier:
        assert self.profile is not None and self.rt.policy is not None
        tier, _ = entity_tier(self.rt.policy, self.profile, CONTROL, facts, locked=self.locked)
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
    handler: Callable[[ToolContext, dict[str, Any], AuditRecord], Awaitable[dict[str, Any]]]
    input_schema: dict[str, Any] = field(default_factory=lambda: _object({}))
    validator: vol.Schema = field(default_factory=lambda: vol.Schema({}))
    annotations: dict[str, bool] = field(default_factory=lambda: READ_ANNOTATIONS)

    def describe(self) -> dict[str, Any]:
        base = {"name": self.name, "title": self.title, "description": self.description}
        return {**base, "inputSchema": self.input_schema, "annotations": {"title": self.title, **self.annotations}}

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
    area = fb.areas.async_get_area(area_id) if area_id else None
    return sanitize_text(area.name) if area else None


def _name(state: State) -> str:
    return sanitize_text(state.name)


# ---- whoami (§9.1) ---------------------------------------------------------------------


async def _whoami(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    rt, profile = ctx.rt, ctx.profile
    assert profile is not None and rt.policy is not None
    fb = FactsBuilder(rt.hass)
    visible = ctx.visible_states(fb)
    tiers = [ctx.control_tier(facts) for _, facts in visible]
    tools = visible_tools(profile)
    until = unlocked_until(rt, ctx.conn.id)
    unlocked = history.iso(datetime.fromtimestamp(until, UTC)) if until else None
    out = {
        "client": ctx.conn.client_name,
        "profile": profile.name,
        "tools": tools,
        "read": {"entities": len(visible), "domains": sorted({f.domain for _, f in visible})},
        "control": {"allow": tiers.count(Tier.ALLOW), "ask": tiers.count(Tier.ASK), "available": "control" in tools},
        "scripts": [s.entity_id for s in profile.scripts],
        # Proposals arrive in M4: until then an ask is refused, never prompted.
        "approvals": {"available": False, "expiry_seconds": rt.policy.approvals.expiry_seconds},
        "access": {"mode": rt.mode, "locked": ctx.locked, "unlocked_until": unlocked},
        "limits": {
            "entities_per_call": rt.policy.limits.entities_per_call,
            "control_calls_per_hour": rt.policy.limits.control_calls_per_hour,
        },
        "note": "Actions that need approval are refused in this version of MCP Guard; allowed actions run.",
    }
    return tool_result(out)


# ---- list_entities (§9.2) -------------------------------------------------------------


def _match_area(fb: FactsBuilder, query: str) -> str | None:
    if fb.areas.async_get_area(query):
        return query
    q = query.casefold()
    return next((a.id for a in fb.areas.async_list_areas() if a.name.casefold() == q), None)


def _match_floor(fb: FactsBuilder, query: str) -> str | None:
    if fb.floors.async_get_floor(query):
        return query
    q = query.casefold()
    return next((f.floor_id for f in fb.floors.async_list_floors() if f.name.casefold() == q), None)


async def _list_entities(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    fb = FactsBuilder(ctx.rt.hass)
    area_id = floor_id = None
    if args.get("area") and (area_id := _match_area(fb, args["area"])) is None:
        return tool_result({"entities": [], "truncated": False})
    if args.get("floor") and (floor_id := _match_floor(fb, args["floor"])) is None:
        return tool_result({"entities": [], "truncated": False})
    query = (args.get("query") or "").casefold()
    rows: list[dict[str, Any]] = []
    for state, facts in ctx.visible_states(fb):
        if args.get("domain") and facts.domain != args["domain"]:
            continue
        if area_id is not None and facts.area_id != area_id:
            continue
        if floor_id is not None and facts.floor_id != floor_id:
            continue
        if args.get("integration") and facts.platform != args["integration"]:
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
    if not 1 <= len(ids) <= MAX_GET_STATE_IDS:
        raise vol.Invalid(f"entity_ids must contain between 1 and {MAX_GET_STATE_IDS} entity IDs")
    return ids


async def _get_state(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    assert ctx.profile is not None and ctx.rt.policy is not None
    fb = FactsBuilder(ctx.rt.hass)
    states: list[dict[str, Any]] = []
    not_visible = 0
    for eid in args["entity_ids"]:
        state = ctx.rt.hass.states.get(eid)
        if state is None or not fb.usable(eid) or not ctx.sees(fb.facts(eid)):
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

MAX_HISTORY_ENTITIES = 10
MAX_HISTORY_DAYS = 3660


def _when(value: Any) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise vol.Invalid("expected an ISO 8601 date and time")
    reject_templates(value)
    parsed = dt_util.parse_datetime(value) or (
        dt_util.start_of_local_day(d) if (d := dt_util.parse_date(value)) else None
    )
    if parsed is None:
        raise vol.Invalid("expected an ISO 8601 date and time")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.get_default_time_zone())  # the home's time zone
    return dt_util.as_utc(parsed)


def _history_ids(args: dict[str, Any]) -> list[str]:
    raw = list(args.get("entity_ids") or [])
    if "entity_id" in args:
        raw.insert(0, args["entity_id"])
    try:
        ids = normalise_entity_ids(raw)
    except TargetError as err:
        raise ToolError(f"invalid entity_ids: {err}") from err
    if not 1 <= len(ids) <= MAX_HISTORY_ENTITIES:
        raise ToolError(f"give between 1 and {MAX_HISTORY_ENTITIES} entity IDs")
    return ids


async def _get_history(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    ids = _history_ids(args)
    assert ctx.profile is not None and ctx.rt.policy is not None
    hass = ctx.rt.hass
    now = dt_util.utcnow()
    end = min(args.get("end") or now, now)
    start = args.get("start") or end - timedelta(hours=args["hours"])
    if start >= end:
        raise ToolError("start must be before end (and in the past).")
    if end - start > timedelta(days=MAX_HISTORY_DAYS):
        raise ToolError(f"the span may be at most {MAX_HISTORY_DAYS} days; page through it with start/end.")
    fb = FactsBuilder(hass)
    visible = [e for e in ids if fb.usable(e) and ctx.sees(fb.facts(e))]
    meta: dict[str, Any] = {
        "start": history.iso(start),
        "end": history.iso(end),
        "not_visible": len(ids) - len(visible),
    }
    if not visible:
        return tool_result({**meta, "series": []})
    if "recorder" not in hass.config.components:
        raise ToolError("History is not available (the recorder is not running).")
    budget = args["max_points"] // len(visible)
    out: list[dict[str, Any]] = []
    for eid in visible:
        resolution = history.pick_resolution(args["resolution"], end - start, budget)
        s = await history.series(hass, eid, start, end, resolution, budget)
        if args["resolution"] == "auto" and resolution == "raw" and "next_start" in s:
            # Too many changes for raw output: aggregate instead of cutting the day short.
            resolution = history.finest_period(end - start, budget)
            s = await history.series(hass, eid, start, end, resolution, budget)
        state = hass.states.get(eid)
        unit = state.attributes.get("unit_of_measurement") if state else None
        out.append({**s, "resolution": resolution, "unit": sanitize_text(unit, 16) if isinstance(unit, str) else None})
    rec.resolved_entities = visible
    meta["truncated"] = any("next_start" in s for s in out)
    if meta["truncated"]:
        meta["hint"] = "Some series were cut at max_points; call again with start set to next_start."
    if args["format"] == "csv":
        summary = [{k: v for k, v in s.items() if k != "rows"} | {"row_count": len(s["rows"])} for s in out]
        return tool_result({**meta, "format": "csv", "series": summary}, history.to_csv(out))
    return tool_result({**meta, "series": out})


# ---- list_areas (§9.5) --------------------------------------------------------------------


async def _list_areas(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    hass = ctx.rt.hass
    fb = FactsBuilder(hass)
    counts = Counter(f.area_id for _, f in ctx.visible_states(fb) if f.area_id)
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


# ---- control (§9.6) -----------------------------------------------------------------------

SWITCHABLE = frozenset({"light", "switch", "fan", "climate", "humidifier"})
SERVICE_TIMEOUT = 10.0
TARGET_MAX = {"entity_id": 20, "area_id": 5, "device_id": 5, "label_id": 5, "floor_id": 2}


@dataclass(frozen=True)
class Action:
    domains: frozenset[str]
    service: str
    field: str | None = None  # service data key for `value`
    fixed: tuple[float, float] | None = None  # value range for every entity
    attr_range: tuple[str, str] | None = None  # value range from each entity's attributes
    attr_list: str | None = None  # value must be in this attribute list

    def check(self, value: Any, state: State) -> str | None:
        """Why `value` is not accepted by this entity, or None if it is (§9.6, B13)."""
        if self.field is None:
            return "this action takes no value" if value is not None else None
        if value is None:
            return "a value is required"
        if self.attr_list is not None:
            options = state.attributes.get(self.attr_list)
            if not isinstance(value, str) or not isinstance(options, (list, tuple)):
                return "this entity does not support it"
            allowed = [str(o) for o in options]
            return None if value in allowed else f"expected one of {', '.join(sanitize_text(o, 32) for o in allowed)}"
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return "a number is required"
        if self.fixed is not None:
            low, high = self.fixed
        else:
            assert self.attr_range is not None
            low_raw, high_raw = (state.attributes.get(a) for a in self.attr_range)
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (low_raw, high_raw)):
                return "this entity does not support it"
            low, high = float(low_raw), float(high_raw)  # type: ignore[arg-type]
        return None if low <= value <= high else f"expected {low:g} to {high:g}"


ACTIONS: dict[str, Action] = {
    "turn_on": Action(SWITCHABLE, "turn_on"),
    "turn_off": Action(SWITCHABLE, "turn_off"),
    "set_brightness": Action(frozenset({"light"}), "turn_on", "brightness_pct", fixed=(1, 100)),
    "set_color_temp": Action(
        frozenset({"light"}),
        "turn_on",
        "color_temp_kelvin",
        attr_range=("min_color_temp_kelvin", "max_color_temp_kelvin"),
    ),
    "set_temperature": Action(
        frozenset({"climate"}), "set_temperature", "temperature", attr_range=("min_temp", "max_temp")
    ),
    "set_hvac_mode": Action(frozenset({"climate"}), "set_hvac_mode", "hvac_mode", attr_list="hvac_modes"),
    "set_fan_mode": Action(frozenset({"climate"}), "set_fan_mode", "fan_mode", attr_list="fan_modes"),
    "set_percentage": Action(frozenset({"fan"}), "set_percentage", "percentage", fixed=(0, 100)),
    "set_humidity": Action(
        frozenset({"humidifier"}), "set_humidity", "humidity", attr_range=("min_humidity", "max_humidity")
    ),
}


def _control_target(value: Any) -> dict[str, list[str]]:
    if not isinstance(value, dict) or not value:
        raise vol.Invalid("target must be an object with at least one of " + ", ".join(TARGET_KEYS))
    out: dict[str, list[str]] = {}
    for key, raw in value.items():
        if key not in TARGET_MAX:
            raise vol.Invalid(f"unknown target key {sanitize_text(str(key), 32)}")
        items = [raw] if isinstance(raw, str) else raw
        if not isinstance(items, list):
            raise vol.Invalid(f"{key} must be a list of strings")
        try:
            ids = normalise_entity_ids(items) if key == "entity_id" else normalise_registry_ids(items)
        except TargetError as err:
            raise vol.Invalid(f"{key}: {err}") from err
        if len(ids) > TARGET_MAX[key]:
            raise vol.Invalid(f"{key} takes at most {TARGET_MAX[key]} items")
        if ids:
            out[key] = ids
    if not out:
        raise vol.Invalid("target is empty")
    return out


def _control_value(value: Any) -> float | str:
    if isinstance(value, str):
        return reject_templates(value[:64])
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise vol.Invalid("value must be a number or a string")
    return value


def _denied(reason: str, text_key: str = "deny") -> dict[str, Any]:
    return {"status": "denied", "reason": reason, "message": TEXT[text_key]}


async def _control(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> dict[str, Any]:
    rt, profile = ctx.rt, ctx.profile
    assert profile is not None and rt.policy is not None
    rec.idempotency_key = args["idempotency_key"]
    key = f"{ctx.conn.id}:{args['idempotency_key']}"
    canonical = json.dumps({k: v for k, v in args.items() if k not in ("idempotency_key", "reason")}, sort_keys=True)
    args_hash = hashlib.sha256(canonical.encode()).hexdigest()
    if (prev := rt.idempotency.get(key)) is not None:
        if prev.result is None:
            raise ToolError("A call with this idempotency_key is still running. Call again shortly.")
        out, decision = prev.result
        # B19: the first result, unchanged, whatever the arguments; a mismatch is audited as a conflict.
        ctx.finish(rec, decision=decision, outcome="replay" if prev.args_hash == args_hash else "conflict")
        return tool_result(out, is_error=out["status"] != "done")
    rt.limit_control_profile.limit = rt.policy.limits.control_calls_per_hour
    if not rt.limit_control_profile.hit(profile.name):
        ctx.finish(rec, decision="deny", rule="rate_limit", outcome="rate_limited")
        return tool_result(_denied("rate_limited", "rate_limited"), TEXT["rate_limited"], is_error=True)
    entry = rt.idempotency.start(key, args_hash)
    try:
        out, decision = await _control_once(ctx, args, rec)
    except BaseException:
        rt.idempotency.forget(key)  # invalid calls and crashes are not remembered
        raise
    entry.result = (out, decision)
    return tool_result(out, out.get("message"), is_error=out["status"] != "done")


async def _control_once(ctx: ToolContext, args: dict[str, Any], rec: AuditRecord) -> tuple[dict[str, Any], str | None]:
    rt, profile, policy, hass = ctx.rt, ctx.profile, ctx.rt.policy, ctx.rt.hass
    assert profile is not None and policy is not None
    name, value = args["action"], args.get("value")
    action = ACTIONS[name]
    res = resolve_target(hass, args["target"], action.domains)
    rec.resolved_entities = res.entities
    rec.detail["target_hash"] = fingerprint(name, value, res.entities)

    def deny(rule: str | None, reason: str, text_key: str = "deny") -> tuple[dict[str, Any], str | None]:
        ctx.finish(rec, decision="deny", rule=rule, outcome="denied")
        return _denied(reason, text_key), "deny"

    if res.too_deep:
        return deny("group_depth", "policy")  # unresolved means denied (B8)
    if res.missing:
        # P5/B30: a named entity that is missing, disabled or hidden denies the whole call exactly
        # like a denied one, so an agent cannot probe which hidden entities exist.
        return deny("unresolved", "policy")
    fb = FactsBuilder(hass)
    facts = [fb.facts(e) for e in [*res.entities, *res.groups]] if res.entities else []
    decision = evaluate(
        policy, profile, CONTROL, facts, enabled=rt.enabled, quiet=ctx.quiet, locked=ctx.locked, allow_ask=ctx.ask_tier
    )
    if decision.tier is Tier.DENY and ctx.locked and decision.reason == "policy":
        unlocked = evaluate(policy, profile, CONTROL, facts, enabled=True)
        ctx.lock_blocked = unlocked.tier is not Tier.DENY
    if decision.tier is Tier.DENY:
        if decision.reason == "quiet":
            return deny(decision.rule, "quiet", "quiet")
        if decision.reason == "disabled":
            return deny("kill_switch", "disabled", "disabled")
        return deny(decision.rule or decision.reason, "policy")
    # Policy first, so a denied entity never reveals its domain or attributes. Everything below is allowed.
    for eid in res.entities:
        domain = eid.partition(".")[0]
        if domain not in action.domains:
            raise ToolError(f"{name} does not apply to {domain} entities ({eid}).")
        state = hass.states.get(eid)
        problem = action.check(value, state) if state else "the entity is unavailable"
        if problem:
            raise ToolError(f"Invalid value for {eid}: {problem}.")
    if decision.tier is Tier.ASK:
        ctx.finish(rec, decision="ask", rule=decision.rule, outcome="approval_unavailable")
        return _denied("needs_approval", "needs_approval"), "ask"

    user_id = rt.entry.data.get(CONF_SYSTEM_USER)
    if not isinstance(user_id, str):
        raise ToolError("MCP Guard has no Home Assistant user to act as; reload the integration.")
    context = Context(user_id=user_id)  # §7.9: the logbook attributes the change to MCP Guard
    by_domain: dict[str, list[str]] = {}
    for eid in res.entities:
        by_domain.setdefault(eid.partition(".")[0], []).append(eid)
    done: list[str] = []
    note = None
    for domain, ids in sorted(by_domain.items()):
        # P2/I4: the only target is an explicit list of entity IDs that passed policy.
        data: dict[str, Any] = {"entity_id": ids}
        if action.field is not None:
            data[action.field] = value
        call = asyncio.ensure_future(
            hass.services.async_call(domain, action.service, data, blocking=True, context=context)
        )
        try:
            async with asyncio.timeout(SERVICE_TIMEOUT):
                await asyncio.shield(call)
        except TimeoutError:
            call.add_done_callback(_late_failure)
            note = "Home Assistant is still carrying this out; check the state shortly."
        except Exception as err:
            if isinstance(err, HomeAssistantError | vol.Invalid):
                message = sanitize_text(str(err) or type(err).__name__, 200)
            else:
                _LOGGER.exception("Service %s.%s failed during a control call", domain, action.service)
                message = "Home Assistant could not carry this out; the owner can check its log."
            ctx.finish(rec, decision="allow", rule=decision.rule, outcome="service_error", ha_result=message)
            return {"status": "error", "entities": done, "message": message, "audit_id": rec.id}, "allow"
        done.extend(ids)
    ctx.finish(rec, decision="allow", rule=decision.rule, outcome="ok", ha_result="timeout" if note else "ok")
    out: dict[str, Any] = {"status": "done", "entities": done, "audit_id": rec.id} | ({"note": note} if note else {})
    return out, "allow"


def _late_failure(call: asyncio.Future[Any]) -> None:
    """A service call that outlived SERVICE_TIMEOUT: log its failure instead of losing it."""
    if not call.cancelled() and (err := call.exception()) is not None:
        _LOGGER.warning("A control call that timed out later failed: %s", err)


# ---- registry --------------------------------------------------------------------------


def _object(properties: dict[str, Any], required: list[str] | None = None, **extra: Any) -> dict[str, Any]:
    req = {"required": required} if required else {}
    return {"type": "object", **req, "properties": properties, "additionalProperties": False, **extra}


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            "whoami",
            "What can I do?",
            "Your client, profile and permissions in this home. Call this first.",
            _whoami,
        ),
        Tool(
            "list_entities",
            "List entities",
            (
                "List Home Assistant entities you may see, with their state and whether you may "
                "control them (allow, ask = needs the owner's approval, deny). Filter by domain, "
                "area, floor, integration or text."
            ),
            _list_entities,
            input_schema=_object(
                {
                    "domain": {"type": "string", "description": "For example light, climate, sensor"},
                    "area": {"type": "string", "description": "Area name or ID"},
                    "floor": {"type": "string", "description": "Floor name or ID"},
                    "integration": {"type": "string", "description": "Integration domain, e.g. hue, zha"},
                    "query": {"type": "string", "maxLength": 64, "description": "Matches entity ID or name"},
                    "verb": {"enum": [READ, CONTROL], "default": READ},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 100},
                }
            ),
            validator=vol.Schema(
                {
                    vol.Optional("domain"): vol.All(str, vol.Match(r"^[a-z_]{1,64}$")),
                    vol.Optional("area"): vol.All(str, vol.Length(min=1, max=128), reject_templates),
                    vol.Optional("floor"): vol.All(str, vol.Length(min=1, max=128), reject_templates),
                    vol.Optional("integration"): vol.All(str, vol.Match(r"^[a-z0-9_]{1,64}$")),
                    vol.Optional("query"): vol.All(str, vol.Length(max=64), reject_templates),
                    vol.Optional("verb", default=READ): vol.In([READ, CONTROL]),
                    vol.Optional("limit", default=100): _int_range(1, 200),
                }
            ),
        ),
        Tool(
            "get_state",
            "Get state",
            (
                "Current state and selected attributes of up to 20 entities. Entities you may not "
                "see, or that do not exist, are only counted in not_visible."
            ),
            _get_state,
            input_schema=_object(
                {"entity_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 20}},
                required=["entity_ids"],
            ),
            validator=vol.Schema({vol.Required("entity_ids"): _get_state_ids}),
        ),
        Tool(
            "get_history",
            "Get history",
            (
                "History of up to 10 entities for analysis, from the last hours to years back. "
                "resolution 'auto' returns state changes for spans up to a day, otherwise mean/min/max "
                "(and 'change' for meters) per 5 minutes, hour, day, week or month: from long-term "
                "statistics where Home Assistant keeps them, which go back years, else from recorded "
                "states (about the last 10 days). Rows are [t, ...columns]. format 'csv' returns one CSV "
                "table as text. If truncated, call again with start = next_start."
            ),
            _get_history,
            input_schema=_object(
                {
                    "entity_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 10},
                    "entity_id": {"type": "string", "description": "Shorthand for one entity"},
                    "hours": {"type": "integer", "minimum": 1, "maximum": 8784, "default": 24},
                    "start": {"type": "string", "description": "ISO 8601; overrides hours"},
                    "end": {"type": "string", "description": "ISO 8601; default now"},
                    "resolution": {"enum": list(history.RESOLUTIONS), "default": "auto"},
                    "format": {"enum": ["rows", "csv"], "default": "rows"},
                    "max_points": {"type": "integer", "minimum": 10, "maximum": 2000, "default": 1000},
                }
            ),
            validator=vol.Schema(
                {
                    vol.Optional("entity_ids"): [vol.All(str, vol.Length(max=255))],
                    vol.Optional("entity_id"): vol.All(str, vol.Length(max=255)),
                    vol.Optional("hours", default=24): _int_range(1, 8784),
                    vol.Optional("start"): _when,
                    vol.Optional("end"): _when,
                    vol.Optional("resolution", default="auto"): vol.In(history.RESOLUTIONS),
                    vol.Optional("format", default="rows"): vol.In(["rows", "csv"]),
                    vol.Optional("max_points", default=1000): _int_range(10, 2000),
                }
            ),
        ),
        Tool(
            "control",
            "Control devices",
            (
                "Switch lights, switches, fans, climate and humidifiers, or set brightness, colour "
                "temperature, temperature, modes, fan speed or humidity. Target entity IDs (preferred), "
                "or areas, devices, labels or floors. Every target entity must be allowed for you, or the "
                "whole call is denied. Use a new idempotency_key per intended action."
            ),
            _control,
            input_schema=_object(
                {
                    "action": {"enum": list(ACTIONS)},
                    "target": _object(
                        {
                            key: {"type": "array", "items": {"type": "string"}, "maxItems": limit}
                            for key, limit in TARGET_MAX.items()
                        },
                        minProperties=1,
                    ),
                    "value": {
                        "type": ["number", "string"],
                        "description": "brightness 1-100, kelvin, temperature, mode, percentage or humidity",
                    },
                    "reason": {"type": "string", "maxLength": 200, "description": "Why, in a few words"},
                    "idempotency_key": {"type": "string", "minLength": 8, "maxLength": 64},
                },
                required=["action", "target", "idempotency_key"],
            ),
            validator=vol.Schema(
                {
                    vol.Required("action"): vol.In(list(ACTIONS)),
                    vol.Required("target"): _control_target,
                    vol.Optional("value"): _control_value,
                    vol.Optional("reason"): vol.All(str, vol.Length(max=200), reject_templates),
                    vol.Required("idempotency_key"): vol.All(str, vol.Match(r"^[A-Za-z0-9_.:-]{8,64}$")),
                }
            ),
            annotations=WRITE_ANNOTATIONS,
        ),
        Tool("list_areas", "List areas", "Floors and areas that contain entities you may see.", _list_areas),
    )
}


def visible_tools(profile: Profile) -> list[str]:
    """Tools implemented in this version that the profile may use (§9.11)."""
    return sorted(profile_tools(profile) & TOOLS.keys())
