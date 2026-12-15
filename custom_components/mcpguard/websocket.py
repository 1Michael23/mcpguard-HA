"""Admin-only WebSocket commands for the panel (plan §14.4). M1 subset.

Nothing here is reachable with an MCP Guard token: these run on HA's own
WebSocket API and every command requires an HA admin (P4, I1).

Note: `id` is the WebSocket message ID, so payload IDs use explicit names
(`connection_id`, `request_id`).
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import probatio as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .facts import FactsBuilder
from .policy.engine import CONTROL, READ, entity_tier
from .runtime import Runtime


@callback
def async_register(hass: HomeAssistant) -> None:
    for handler in (
        ws_connections_list,
        ws_connections_revoke,
        ws_connections_set_profile,
        ws_requests_list,
        ws_requests_decide,
        ws_tokens_create_static,
        ws_audit_query,
        ws_policy_preview,
    ):
        websocket_api.async_register_command(hass, handler)


def _rt(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int) -> Runtime | None:
    rt: Runtime | None = hass.data.get(DOMAIN)
    if rt is None:
        connection.send_error(msg_id, "not_loaded", "MCP Guard is not loaded")
    return rt


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/connections/list"})
@callback
def ws_connections_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    conns = sorted(rt.store.connections.values(), key=lambda c: c.created_at, reverse=True)
    connection.send_result(msg["id"], {"connections": [asdict(c) for c in conns if not c.revoked]})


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
    if rt.profile(msg["profile"]) is None:
        connection.send_error(msg["id"], "invalid_profile", "unknown profile")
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
    if rt.profile(msg["profile"]) is None:
        connection.send_error(msg["id"], "invalid_profile", "unknown profile")
        return
    conn = await rt.store.create_connection(
        client_id="static",
        client_name=msg["name"],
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
        vol.Optional("entity_id"): str,
        vol.Optional("limit", default=100): vol.All(int, vol.Range(1, 500)),
    }
)
@callback
def ws_audit_query(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    connection.send_result(
        msg["id"],
        {
            "records": rt.audit.query(
                since=msg.get("since"),
                until=msg.get("until"),
                client=msg.get("client"),
                decision=msg.get("decision"),
                entity_id=msg.get("entity_id"),
                limit=msg["limit"],
            )
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/policy/preview", vol.Required("profile"): str})
@callback
def ws_policy_preview(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Entities by tier for one profile (the panel's Permissions tab)."""
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    profile = rt.profile(msg["profile"])
    if profile is None or rt.policy is None:
        connection.send_error(msg["id"], "invalid_profile", rt.policy_error or "unknown profile")
        return
    fb = FactsBuilder(hass)
    out: dict[str, dict[str, list[str]]] = {READ: {}, CONTROL: {}}
    for state in hass.states.async_all():
        if not fb.usable(state.entity_id):
            continue
        facts = fb.facts(state.entity_id)
        for verb in (READ, CONTROL):
            tier, _ = entity_tier(rt.policy, profile, verb, facts)
            out[verb].setdefault(tier.label, []).append(state.entity_id)
    connection.send_result(
        msg["id"],
        {
            "profile": profile.name,
            "read": {k: sorted(v) for k, v in out[READ].items() if k != "deny"},
            "control": {k: sorted(v) for k, v in out[CONTROL].items() if k != "deny"},
            "scripts": [{"entity_id": s.entity_id, "tier": s.tier.label} for s in profile.scripts],
        },
    )
