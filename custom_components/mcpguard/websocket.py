"""Admin-only WebSocket commands for the panel (plan §14.4). M1 subset.

Nothing here is reachable with an MCP Guard token: these run on HA's own
WebSocket API and every command requires an HA admin (P4, I1).

Note: `id` is the WebSocket message ID, so payload IDs use explicit names
(`connection_id`, `request_id`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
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
from .const import DOMAIN
from .facts import FactsBuilder
from .policy.schema import profile_tools
from .readfilter import sanitize_text
from .runtime import Runtime

_LOGGER = logging.getLogger(__name__)
_WS_SUBSCRIPTIONS = f"{DOMAIN}_ws_subscriptions"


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


def _rt(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int) -> Runtime | None:
    rt: Runtime | None = hass.data.get(DOMAIN)
    if rt is None:
        connection.send_error(msg_id, "not_loaded", "MCP Guard is not loaded")
    return rt


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/status"})
@callback
def ws_status(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Connector URL, the kill switch's current entity ID and open repairs, for the panel header."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    # Look the switch up by unique ID: the owner may have renamed its entity ID.
    reg = er.async_get(hass)
    kill_switch = reg.async_get_entity_id("switch", DOMAIN, f"{rt.entry.entry_id}_enabled")
    mode_entity = reg.async_get_entity_id("select", DOMAIN, f"{rt.entry.entry_id}_mode")
    qh = rt.policy.approvals.quiet_hours if rt.policy else None
    issues = [
        issue_id
        for (domain, issue_id), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN and issue.active and not issue.dismissed_version
    ]
    connection.send_result(
        msg["id"],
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
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/profiles/list"})
@callback
def ws_profiles_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Profiles and client mappings for the panel's selectors."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    if rt.policy is None:
        connection.send_error(msg["id"], "invalid_policy", rt.policy_error or "MCP Guard policy is invalid")
        return
    profiles = [
        {
            "name": profile.name,
            "ask_tier": profile.ask_tier,
            "tools": sorted(profile_tools(profile)),
        }
        for profile in rt.policy.profiles.values()
    ]
    clients = []
    for client_id, config in sorted(rt.clients().items()):
        if not isinstance(config, dict):
            continue
        name = config.get("name", client_id)
        profile = config.get("profile", "")
        clients.append(
            {
                "client_id": client_id,
                "name": str(name),
                "profile": str(profile),
            }
        )
    connection.send_result(msg["id"], {"profiles": profiles, "clients": clients})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/connections/list"})
@callback
def ws_connections_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    conns = sorted(rt.store.connections.values(), key=lambda c: c.created_at, reverse=True)
    connection.send_result(
        msg["id"],
        {
            "connections": [
                {**asdict(c), "locked": access.is_locked(rt, c), "unlocked_until": access.unlocked_until(rt, c.id)}
                for c in conns
                if not c.revoked
            ]
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/connections/unlock",
        vol.Required("connection_id"): str,
        vol.Optional("hours"): vol.All(int, vol.Range(1, 24)),
    }
)
@callback
def ws_connections_unlock(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """§10.8: unlock one connection from the panel (an open unlock prompt is approved with it)."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    conn = rt.store.connections.get(msg["connection_id"])
    if conn is None or conn.revoked:
        connection.send_error(msg["id"], "not_found", "unknown connection")
        return
    prompt_id = rt.unlock_prompts.get(conn.id)
    if prompt_id and msg.get("hours") is None and rt.broker.decide_panel(prompt_id, True, connection.user.id):
        connection.send_result(msg["id"], {"unlocked_until": access.unlocked_until(rt, conn.id)})
        return
    if not access.unlock(rt, conn.id, by=connection.user.id, via="panel", hours=msg.get("hours")):
        connection.send_error(msg["id"], "quiet", "MCP Guard is in quiet mode; change the mode first")
        return
    connection.send_result(msg["id"], {"unlocked_until": access.unlocked_until(rt, conn.id)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/connections/lock", vol.Optional("connection_id"): str}
)
@callback
def ws_connections_lock(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Lock one connection now, or every connection without `connection_id`."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    count = access.lock(rt, msg.get("connection_id"), by=connection.user.id)
    connection.send_result(msg["id"], {"locked": count})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/connections/revoke", vol.Required("connection_id"): str}
)
@websocket_api.async_response
async def ws_connections_revoke(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    conn = rt.store.connections.get(msg["connection_id"])
    if conn is None or not await rt.store.revoke_connection(conn.id):
        connection.send_error(msg["id"], "not_found", "unknown connection")
        return
    rt.audit.event("connection_revoked", connection_id=conn.id, client=conn.client_name, approver=connection.user.id)
    hass.bus.async_fire(
        f"{DOMAIN}_connection", {"connection_id": conn.id, "client": conn.client_name, "change": "revoked"}
    )
    connection.send_result(msg["id"], {})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/connections/set_profile",
        vol.Required("connection_id"): str,
        vol.Required("profile"): str,
    }
)
@websocket_api.async_response
async def ws_connections_set_profile(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    profile = rt.profile(msg["profile"])
    if profile is None:
        connection.send_error(msg["id"], "invalid_profile", "unknown profile")
        return
    existing = rt.store.connections.get(msg["connection_id"])
    if existing is not None and not existing.revoked and existing.kind == "static" and profile.ask_tier:
        connection.send_error(
            msg["id"],
            "ask_tier_not_allowed",
            "static connections require a profile with ask_tier disabled",
        )
        return
    conn = await rt.store.set_profile(msg["connection_id"], msg["profile"])
    if conn is None:
        connection.send_error(msg["id"], "not_found", "unknown connection")
        return
    rt.audit.event(
        "connection_profile_changed",
        connection_id=conn.id,
        client=conn.client_name,
        profile=conn.profile,
        approver=connection.user.id,
    )
    connection.send_result(msg["id"], asdict(conn))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/connections/requests/list"})
@callback
def ws_requests_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    connection.send_result(msg["id"], {"requests": [r.public() for r in rt.requests.values() if r.status == "pending"]})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/connections/requests/decide",
        vol.Required("request_id"): str,
        vol.Required("decision"): vol.In(["approve", "reject"]),
    }
)
@callback
def ws_requests_decide(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """§7.6 fallback: approve a connection request in the panel."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    req = rt.requests.get(msg["request_id"])
    if req is None or req.prompt_id is None:
        connection.send_error(msg["id"], "not_found", "unknown request")
        return
    if req.status != "pending":
        connection.send_error(msg["id"], "not_found", "request is no longer pending")
        return
    prompt = rt.broker.decide_panel(req.prompt_id, msg["decision"] == "approve", connection.user.id)
    if prompt is None:
        connection.send_error(msg["id"], "not_allowed", "request closed, or you are not an approver")
        return
    connection.send_result(msg["id"], req.public())


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/tokens/create_static",
        vol.Required("name"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("profile"): str,
    }
)
@websocket_api.async_response
async def ws_tokens_create_static(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """§7.8: static token for unattended agents, shown once. Static connections get no ask tier."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    if rt.policy is None:
        connection.send_error(msg["id"], "invalid_policy", rt.policy_error or "MCP Guard policy is invalid")
        return
    profile = rt.profile(msg["profile"])
    if profile is None:
        connection.send_error(msg["id"], "invalid_profile", "unknown profile")
        return
    if profile.ask_tier:
        connection.send_error(
            msg["id"],
            "ask_tier_not_allowed",
            "static tokens require a profile with ask_tier disabled; asks would become denies",
        )
        return
    name = sanitize_text(msg["name"], 64)
    if not name:
        connection.send_error(msg["id"], "invalid_name", "name must not be empty")
        return
    conn = await rt.store.create_connection(
        client_id="static",
        client_name=name,
        profile=msg["profile"],
        kind="static",
        approved_by=connection.user.id,
    )
    token = await rt.store.issue_static(conn)
    rt.audit.event(
        "connection_created",
        connection_id=conn.id,
        client=conn.client_name,
        profile=conn.profile,
        approver=connection.user.id,
        detail={"kind": "static"},
    )
    connection.send_result(msg["id"], {"connection_id": conn.id, "token": token})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/audit/query",
        vol.Optional("since"): str,
        vol.Optional("until"): str,
        vol.Optional("client"): str,
        vol.Optional("decision"): str,
        vol.Optional("tool"): str,
        vol.Optional("entity_id"): str,
        vol.Optional("area_id"): str,
        vol.Optional("floor_id"): str,
        vol.Optional("integration"): str,
        vol.Optional("limit", default=100): vol.All(int, vol.Range(1, 500)),
    }
)
@callback
def ws_audit_query(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Records newest first. Area, floor and integration filters use where entities are *now*."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    fb = FactsBuilder(hass)
    connection.send_result(
        msg["id"],
        {
            "records": rt.audit.query(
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
            "facets": {**rt.audit.facets(), **_place_facets(hass, fb, rt)},
        },
    )


FACET_PLACES = 50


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
    entities = {e for rec in rt.audit.records for e in rec.resolved_entities}
    areas: dict[str, str] = {}
    floors: dict[str, str] = {}
    platforms: set[str] = set()
    for entity_id in entities:
        f = fb.facts(entity_id)
        if f.area_id and (area := fb.areas.async_get_area(f.area_id)):
            areas[f.area_id] = sanitize_text(area.name, 64)
        if f.floor_id and (floor := fb.floors.async_get_floor(f.floor_id)):
            floors[f.floor_id] = sanitize_text(floor.name, 64)
        if f.platform:
            platforms.add(f.platform)

    def options(values: dict[str, str]) -> list[dict[str, str]]:
        return [{"value": k, "label": v} for k, v in sorted(values.items(), key=lambda kv: kv[1].casefold())][
            :FACET_PLACES
        ]

    return {
        "areas": options(areas),
        "floors": options(floors),
        "integrations": options({p: integration_name(hass, p) for p in platforms}),
    }


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Live change notifications for the panel; payloads stay small, the panel refetches."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return

    def send(payload: dict[str, Any]) -> None:
        try:
            connection.send_event(msg["id"], payload)
        except Exception:  # noqa: BLE001 - a closed socket must not break audit/broker callers
            _LOGGER.debug("Could not forward panel event for subscription %s", msg["id"])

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

    @callback
    def on_connection(event: Event) -> None:
        send({**event.data, "kind": "connection"})

    @callback
    def on_decision(event: Event) -> None:
        send({**event.data, "kind": "decision"})

    unsubs = [
        rt.audit.subscribe(on_audit),
        rt.broker.subscribe(on_prompt),
        hass.bus.async_listen(f"{DOMAIN}_connection", on_connection),
        hass.bus.async_listen(f"{DOMAIN}_decision", on_decision),
    ]
    removed = False

    active: dict[str, set[Callable[[], None]]] = hass.data.setdefault(_WS_SUBSCRIPTIONS, {})
    entry_id = rt.entry.entry_id
    subs = active.get(entry_id)
    if subs is None:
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

        rt.entry.async_on_unload(cleanup)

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
    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])
