"""Admin-only WebSocket commands for the panel (plan §14.4). M1 subset.

Nothing here is reachable with an MCP Guard token: these run on HA's own
WebSocket API and every command requires an HA admin (P4, I1).

Note: `id` is the WebSocket message ID, so payload IDs use explicit names
(`connection_id`, `request_id`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from functools import wraps
import logging
from typing import Any

import probatio as vol

from homeassistant.components import websocket_api
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.loader import async_get_loaded_integration

from . import access
from .audit import FACET_LIMIT
from .const import DOMAIN
from .facts import FactsBuilder
from .policy.schema import profile_tools
from .readfilter import sanitize_text
from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)
_WS_SUBSCRIPTIONS = f"{DOMAIN}_ws_subscriptions"

type WsConnection = websocket_api.ActiveConnection
type WsMessage = dict[str, Any]


class WsError(Exception):
    """A command failure sent back as a WebSocket error response."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class WsCall:
    """Per-message context: HA objects, runtime and response helper."""

    def __init__(self, hass: HomeAssistant, connection: WsConnection, msg: WsMessage, rt: Runtime) -> None:
        self.hass = hass
        self.connection = connection
        self.msg = msg
        self.rt = rt
        self.id = msg["id"]
        self.user = connection.user

    def send(self, result: Any = None) -> None:
        self.connection.send_result(self.id, result)


@callback
def async_register(hass: HomeAssistant) -> None:
    for handler in (
        ws_status,
        ws_profiles_list,
        ws_connections_list,
        ws_connections_revoke,
        ws_connections_unlock,
        ws_connections_lock,
        ws_connections_set_profile,
        ws_requests_list,
        ws_requests_decide,
        ws_tokens_create_static,
        ws_audit_query,
        ws_subscribe,
    ):
        websocket_api.async_register_command(hass, handler)


def _rt(hass: HomeAssistant, connection: WsConnection, msg_id: int) -> Runtime | None:
    rt: Runtime | None = hass.data.get(DOMAIN)
    if rt is None:
        connection.send_error(msg_id, "not_loaded", "MCP Guard is not loaded")
    return rt


def ws_command(
    name: str, schema: dict[Any, Any] | None = None, *, async_: bool = False
) -> Callable[[Callable[..., Any]], Any]:
    """Register an admin-only `DOMAIN/name` command; handlers get a WsCall context."""
    full_schema = {vol.Required("type"): f"{DOMAIN}/{name}", **(schema or {})}

    def decorate(handler: Callable[..., Any]) -> Any:
        if async_:

            @wraps(handler)
            async def target(hass: HomeAssistant, connection: WsConnection, msg: WsMessage) -> None:
                if (rt := _rt(hass, connection, msg["id"])) is None:
                    return
                try:
                    await handler(WsCall(hass, connection, msg, rt))
                except WsError as err:
                    connection.send_error(msg["id"], err.code, err.message)

            registered: Any = websocket_api.async_response(target)
        else:

            @callback
            @wraps(handler)
            def target(hass: HomeAssistant, connection: WsConnection, msg: WsMessage) -> None:
                if (rt := _rt(hass, connection, msg["id"])) is None:
                    return
                try:
                    handler(WsCall(hass, connection, msg, rt))
                except WsError as err:
                    connection.send_error(msg["id"], err.code, err.message)

            registered = target
        registered = websocket_api.websocket_command(full_schema)(registered)
        return websocket_api.require_admin(registered)

    return decorate


@ws_command("status")
def ws_status(ctx: WsCall) -> None:
    """Connector URL, the kill switch's current entity ID and open repairs, for the panel header."""
    # Look the switch up by unique ID: the owner may have renamed its entity ID.
    reg = er.async_get(ctx.hass)
    kill_switch = reg.async_get_entity_id("switch", DOMAIN, f"{ctx.rt.entry.entry_id}_enabled")
    mode_entity = reg.async_get_entity_id("select", DOMAIN, f"{ctx.rt.entry.entry_id}_mode")
    rt = ctx.rt
    qh = rt.policy.approvals.quiet_hours if rt.policy else None
    issues = [
        issue_id
        for (domain, issue_id), issue in ir.async_get(ctx.hass).issues.items()
        if domain == DOMAIN and issue.active and not issue.dismissed_version
    ]
    ctx.send(
        {
            "connector_url": rt.resource if rt.base_url else None,
            "kill_switch": kill_switch,
            "enabled": rt.enabled,
            "mode": rt.mode,
            "mode_entity": mode_entity,
            "quiet_hours": {"start": qh.start.strftime("%H:%M"), "end": qh.end.strftime("%H:%M")} if qh else None,
            "unlock_hours": rt.policy.approvals.unlock_hours if rt.policy else None,
            "policy_valid": rt.policy is not None,
            "issues": sorted(issues),
        }
    )


@ws_command("profiles/list")
def ws_profiles_list(ctx: WsCall) -> None:
    """Profiles and client mappings for the panel's selectors."""
    rt = ctx.rt
    if rt.policy is None:
        raise WsError("invalid_policy", rt.policy_error or "MCP Guard policy is invalid")
    profiles = [
        {"name": profile.name, "ask_tier": profile.ask_tier, "tools": sorted(profile_tools(profile))}
        for profile in rt.policy.profiles.values()
    ]
    clients = [
        {"client_id": client_id, "name": str(config["name"]), "profile": str(config["profile"])}
        for client_id, config in sorted(rt.clients().items())
    ]
    ctx.send({"profiles": profiles, "clients": clients})


@ws_command("connections/list")
def ws_connections_list(ctx: WsCall) -> None:
    conns = sorted(ctx.rt.store.connections.values(), key=lambda c: c.created_at, reverse=True)
    ctx.send(
        {
            "connections": [
                {
                    **asdict(c),
                    "locked": access.is_locked(ctx.rt, c),
                    "unlocked_until": access.unlocked_until(ctx.rt, c.id),
                }
                for c in conns
                if not c.revoked
            ]
        }
    )


@ws_command(
    "connections/unlock",
    {vol.Required("connection_id"): str, vol.Optional("hours"): vol.All(int, vol.Range(1, 24))},
)
def ws_connections_unlock(ctx: WsCall) -> None:
    """§10.8: unlock one connection from the panel (an open unlock prompt is approved with it)."""
    conn = ctx.rt.store.connections.get(ctx.msg["connection_id"])
    if conn is None or conn.revoked:
        raise WsError("not_found", "unknown connection")
    prompt_id = ctx.rt.unlock_prompts.get(conn.id)
    approved = prompt_id and ctx.msg.get("hours") is None and ctx.rt.broker.decide_panel(prompt_id, True, ctx.user.id)
    if not approved and not access.unlock(ctx.rt, conn.id, by=ctx.user.id, via="panel", hours=ctx.msg.get("hours")):
        raise WsError("quiet", "MCP Guard is in quiet mode; change the mode first")
    ctx.send({"unlocked_until": access.unlocked_until(ctx.rt, conn.id)})


@ws_command("connections/lock", {vol.Optional("connection_id"): str})
def ws_connections_lock(ctx: WsCall) -> None:
    """Lock one connection now, or every connection without `connection_id`."""
    count = access.lock(ctx.rt, ctx.msg.get("connection_id"), by=ctx.user.id)
    ctx.send({"locked": count})


@ws_command("connections/revoke", {vol.Required("connection_id"): str}, async_=True)
async def ws_connections_revoke(ctx: WsCall) -> None:
    conn = ctx.rt.store.connections.get(ctx.msg["connection_id"])
    if conn is None or not await ctx.rt.store.revoke_connection(conn.id):
        raise WsError("not_found", "unknown connection")
    ctx.rt.audit.event("connection_revoked", connection_id=conn.id, client=conn.client_name, approver=ctx.user.id)
    ctx.hass.bus.async_fire(
        f"{DOMAIN}_connection", {"connection_id": conn.id, "client": conn.client_name, "change": "revoked"}
    )
    ctx.send({})


@ws_command(
    "connections/set_profile",
    {vol.Required("connection_id"): str, vol.Required("profile"): str},
    async_=True,
)
async def ws_connections_set_profile(ctx: WsCall) -> None:
    profile = ctx.rt.profile(ctx.msg["profile"])
    if profile is None:
        raise WsError("invalid_profile", "unknown profile")
    existing = ctx.rt.store.connections.get(ctx.msg["connection_id"])
    if existing is not None and not existing.revoked and existing.kind == "static" and profile.ask_tier:
        raise WsError("ask_tier_not_allowed", "static connections require a profile with ask_tier disabled")
    conn = await ctx.rt.store.set_profile(ctx.msg["connection_id"], ctx.msg["profile"])
    if conn is None:
        raise WsError("not_found", "unknown connection")
    ctx.rt.audit.event(
        "connection_profile_changed",
        connection_id=conn.id,
        client=conn.client_name,
        profile=conn.profile,
        approver=ctx.user.id,
    )
    ctx.send(asdict(conn))


@ws_command("connections/requests/list")
def ws_requests_list(ctx: WsCall) -> None:
    ctx.send({"requests": [r.public() for r in ctx.rt.requests.values() if r.status == "pending"]})


@ws_command(
    "connections/requests/decide",
    {vol.Required("request_id"): str, vol.Required("decision"): vol.In(["approve", "reject"])},
)
def ws_requests_decide(ctx: WsCall) -> None:
    """§7.6 fallback: approve a connection request in the panel."""
    req = ctx.rt.requests.get(ctx.msg["request_id"])
    if req is None or req.prompt_id is None:
        raise WsError("not_found", "unknown request")
    if req.status != "pending":
        raise WsError("not_found", "request is no longer pending")
    prompt = ctx.rt.broker.decide_panel(req.prompt_id, ctx.msg["decision"] == "approve", ctx.user.id)
    if prompt is None:
        raise WsError("not_allowed", "request closed, or you are not an approver")
    ctx.send(req.public())


@ws_command(
    "tokens/create_static",
    {
        vol.Required("name"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("profile"): str,
    },
    async_=True,
)
async def ws_tokens_create_static(ctx: WsCall) -> None:
    """§7.8: static token for unattended agents, shown once. Static connections get no ask tier."""
    if ctx.rt.policy is None:
        raise WsError("invalid_policy", ctx.rt.policy_error or "MCP Guard policy is invalid")
    profile = ctx.rt.profile(ctx.msg["profile"])
    if profile is None:
        raise WsError("invalid_profile", "unknown profile")
    if profile.ask_tier:
        raise WsError(
            "ask_tier_not_allowed",
            "static tokens require a profile with ask_tier disabled; asks would become denies",
        )
    name = sanitize_text(ctx.msg["name"], 64)
    if not name:
        raise WsError("invalid_name", "name must not be empty")
    conn = await ctx.rt.store.create_connection(
        client_id="static",
        client_name=name,
        profile=ctx.msg["profile"],
        kind="static",
        approved_by=ctx.user.id,
    )
    token = await ctx.rt.store.issue_static(conn)
    ctx.rt.audit.event(
        "connection_created",
        connection_id=conn.id,
        client=conn.client_name,
        profile=conn.profile,
        approver=ctx.user.id,
        detail={"kind": "static"},
    )
    ctx.send({"connection_id": conn.id, "token": token})


@ws_command(
    "audit/query",
    {
        **{
            vol.Optional(k): str
            for k in ("since", "until", "client", "decision", "tool", "entity_id", "area_id", "floor_id", "integration")
        },
        vol.Optional("limit", default=100): vol.All(int, vol.Range(1, 500)),
    },
)
def ws_audit_query(ctx: WsCall) -> None:
    """Records newest first. Area, floor and integration filters use where entities are *now*."""
    fb = FactsBuilder(ctx.hass)
    msg = ctx.msg
    ctx.send(
        {
            "records": ctx.rt.audit.query(
                since=msg.get("since"),
                until=msg.get("until"),
                client=msg.get("client"),
                decision=msg.get("decision"),
                tool=msg.get("tool"),
                entity_id=msg.get("entity_id"),
                entity_match=_place_matcher(fb, msg.get("area_id"), msg.get("floor_id"), msg.get("integration")),
                limit=msg["limit"],
            ),
            # Distinct values across the whole log, for the panel's filter menus.
            "facets": {**ctx.rt.audit.facets(), **_place_facets(ctx.hass, fb, ctx.rt)},
        }
    )


FACET_PLACES = FACET_LIMIT


def _place_matcher(
    fb: FactsBuilder, area_id: str | None, floor_id: str | None, integration: str | None
) -> Callable[[str], bool] | None:
    if not (area_id or floor_id or integration):
        return None
    cache: dict[str, bool] = {}

    def match(entity_id: str) -> bool:
        if entity_id not in cache:
            f = fb.facts(entity_id)
            cache[entity_id] = (
                (not area_id or f.area_id == area_id)
                and (not floor_id or f.floor_id == floor_id)
                and (not integration or f.platform == integration)
            )
        return cache[entity_id]

    return match


def integration_name(hass: HomeAssistant, domain: str) -> str:
    try:
        return sanitize_text(async_get_loaded_integration(hass, domain).name, 64)
    except Exception:  # noqa: BLE001 - not loaded (or removed): fall back to the domain
        return domain


def _place_facets(hass: HomeAssistant, fb: FactsBuilder, rt: Runtime) -> dict[str, list[dict[str, str]]]:
    """Areas, floors and integrations of entities that appear in the log, for filter menus."""
    areas: dict[str, str] = {}
    floors: dict[str, str] = {}
    platforms: set[str] = set()
    for entity_id in {e for rec in rt.audit.records for e in rec.resolved_entities}:
        f = fb.facts(entity_id)
        if f.area_id and (area := fb.areas.async_get_area(f.area_id)):
            areas[f.area_id] = sanitize_text(area.name, 64)
        if f.floor_id and (floor := fb.floors.async_get_floor(f.floor_id)):
            floors[f.floor_id] = sanitize_text(floor.name, 64)
        if f.platform:
            platforms.add(f.platform)

    def options(values: dict[str, str]) -> list[dict[str, str]]:
        rows = sorted(values.items(), key=lambda kv: kv[1].casefold())[:FACET_PLACES]
        return [{"value": k, "label": v} for k, v in rows]

    return {
        "areas": options(areas),
        "floors": options(floors),
        "integrations": options({p: integration_name(hass, p) for p in platforms}),
    }


@ws_command("subscribe")
def ws_subscribe(ctx: WsCall) -> None:
    """Live change notifications for the panel; payloads stay small, the panel refetches."""

    def send(payload: dict[str, Any]) -> None:
        try:
            ctx.connection.send_event(ctx.id, payload)
        except Exception:  # noqa: BLE001 - a closed socket must not break audit/broker callers
            _LOGGER.debug("Could not forward panel event for subscription %s", ctx.id)

    @callback
    def on_audit(record: Any) -> None:
        send(
            {
                "kind": "audit",
                "record_id": record.id,
                "audit_event": record.event,
                "decision": record.decision,
            }
        )

    @callback
    def on_prompt(prompt: Any) -> None:
        send({"kind": "prompt", "prompt_id": prompt.id, "prompt_kind": prompt.kind, "state": prompt.state})

    def forward(kind: str) -> Callable[[Event], None]:
        @callback
        def on_event(event: Event) -> None:
            send({**event.data, "kind": kind})

        return on_event

    unsubs = [
        ctx.rt.audit.subscribe(on_audit),
        ctx.rt.broker.subscribe(on_prompt),
        ctx.hass.bus.async_listen(f"{DOMAIN}_connection", forward("connection")),
        ctx.hass.bus.async_listen(f"{DOMAIN}_decision", forward("decision")),
    ]
    removed = False

    active: dict[str, set[Callable[[], None]]] = ctx.hass.data.setdefault(_WS_SUBSCRIPTIONS, {})
    entry_id = ctx.rt.entry.entry_id
    if (subs := active.get(entry_id)) is None:
        subs = active[entry_id] = set()

        @callback
        def cleanup() -> None:
            stale = active.pop(entry_id, None)
            if not stale:
                return
            for close_sub in list(stale):
                try:
                    close_sub()
                except Exception:  # noqa: BLE001 - unloading must not fail on a dead socket
                    _LOGGER.debug("Could not close panel subscription for %s", entry_id)

        ctx.rt.entry.async_on_unload(cleanup)

    def unsubscribe() -> None:
        nonlocal removed
        if removed:
            return
        removed = True
        for unsub in unsubs:
            unsub()
        subs.discard(close)
        subs.discard(unsubscribe)

    def close() -> None:
        send({"kind": "reload"})
        unsubscribe()

    subs.add(close)
    ctx.connection.subscriptions[ctx.id] = unsubscribe
    ctx.send()
