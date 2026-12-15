"""OAuth fixes: events, static revocation, resource matching and rate limits (§7.4, §7.7, §7.8, §14.6, §17.2, §18)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from homeassistant.core import HomeAssistant

from custom_components.mcpguard.const import (
    AUTHORIZE,
    CLAUDE_CALLBACK,
    CLAUDE_CHAT_CIMD,
    DOMAIN,
    REVOKE,
    TOKEN,
)
from custom_components.mcpguard.runtime import RateLimiter

from ..conftest import RESOURCE, VERIFIER, Phone, challenge, connect

pytestmark = pytest.mark.usefixtures("cimd")


def _listen(hass: HomeAssistant) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    hass.bus.async_listen(f"{DOMAIN}_connection", lambda event: events.append(dict(event.data)))
    return events


def _authorize_params(**override: str) -> dict[str, str]:
    return {
        "response_type": "code",
        "client_id": CLAUDE_CHAT_CIMD,
        "redirect_uri": CLAUDE_CALLBACK,
        "code_challenge": challenge(),
        "code_challenge_method": "S256",
        "state": "st4te",
        "resource": RESOURCE,
        "scope": "mcp",
        **override,
    }


# ---- connection events and revocation (§14.6) ----------------------------------------


async def test_connection_events_fire_once_on_create_and_revoke(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    events = _listen(hass)
    tokens = await connect(hass, client, phone)
    await hass.async_block_till_done()
    rt = hass.data[DOMAIN]
    conn = rt.store.authenticate(tokens["access_token"])
    assert conn is not None
    assert events == [{"connection_id": conn.id, "client": "Claude", "change": "created"}]

    events.clear()
    resp = await client.post(REVOKE, data={"token": tokens["refresh_token"]})
    await hass.async_block_till_done()
    assert resp.status == 200
    assert events == [{"connection_id": conn.id, "client": "Claude", "change": "revoked"}]
    revoked = [r for r in rt.audit.records if r.event == "connection_revoked"]
    assert len(revoked) == 1
    assert (revoked[0].connection_id, revoked[0].client) == (conn.id, "Claude")
    assert revoked[0].detail["via"] == "oauth_revoke"

    # Revoking the already-revoked token again is a 200 no-op: no duplicate event or audit.
    events.clear()
    resp = await client.post(REVOKE, data={"token": tokens["refresh_token"]})
    await hass.async_block_till_done()
    assert resp.status == 200
    assert events == []
    assert len([r for r in rt.audit.records if r.event == "connection_revoked"]) == 1


async def test_refresh_reuse_fires_revoked_event_and_audit_once(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    rt = hass.data[DOMAIN]
    conn = rt.store.authenticate(tokens["access_token"])
    assert conn is not None
    events = _listen(hass)

    form = {
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": CLAUDE_CHAT_CIMD,
        "resource": RESOURCE,
    }
    rotated = await client.post(TOKEN, data=form)
    assert rotated.status == 200
    assert events == []  # normal rotation does not revoke

    reuse = await client.post(TOKEN, data=form)
    await hass.async_block_till_done()
    assert reuse.status == 400
    assert (await reuse.json())["error"] == "invalid_grant"
    assert events == [{"connection_id": conn.id, "client": "Claude", "change": "revoked"}]

    reuse_records = [r for r in rt.audit.records if r.event == "refresh_token_reuse"]
    assert len(reuse_records) == 1
    assert (reuse_records[0].connection_id, reuse_records[0].client) == (conn.id, "Claude")
    revoked = [r for r in rt.audit.records if r.event == "connection_revoked"]
    assert len(revoked) == 1
    assert (revoked[0].connection_id, revoked[0].client) == (conn.id, "Claude")
    assert revoked[0].detail["via"] == "refresh_reuse"


async def test_static_token_created_event_and_revoke(hass: HomeAssistant, client: Any, hass_ws_client: Any) -> None:
    rt = hass.data[DOMAIN]
    events = _listen(hass)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/tokens/create_static", "name": "Agent", "profile": "log_agent"})
    result = await ws.receive_json()
    assert result["success"] is True, result
    conn_id = result["result"]["connection_id"]
    token = result["result"]["token"]
    await hass.async_block_till_done()
    conn = rt.store.connections[conn_id]
    assert conn.kind == "static"
    assert events == [{"connection_id": conn.id, "client": "Agent", "change": "created"}]

    events.clear()
    resp = await client.post(REVOKE, data={"token": token})
    await hass.async_block_till_done()
    assert resp.status == 200
    assert conn.revoked is True
    assert rt.store.authenticate(token) is None
    assert events == [{"connection_id": conn.id, "client": "Agent", "change": "revoked"}]
    revoked = [r for r in rt.audit.records if r.event == "connection_revoked"]
    assert len(revoked) == 1
    assert (revoked[0].connection_id, revoked[0].client) == (conn.id, "Agent")
    assert revoked[0].detail["via"] == "oauth_revoke"


# ---- token endpoint rate limits (§17.2) ----------------------------------------------


async def test_refresh_family_rate_limit(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    rt = hass.data[DOMAIN]
    conn = rt.store.authenticate(tokens["access_token"])
    assert conn is not None
    rt.limit_token_family = RateLimiter(2, 60)
    refresh = tokens["refresh_token"]
    for _ in range(2):
        resp = await client.post(
            TOKEN,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh,
                "client_id": CLAUDE_CHAT_CIMD,
                "resource": RESOURCE,
            },
        )
        assert resp.status == 200
        refresh = (await resp.json())["refresh_token"]

    blocked = await client.post(
        TOKEN,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh,
            "client_id": CLAUDE_CHAT_CIMD,
            "resource": RESOURCE,
        },
    )
    assert blocked.status == 429
    assert (await blocked.json())["error"] == "slow_down"

    # The rejected request must not have rotated or consumed the refresh token.
    rt.limit_token_family = RateLimiter(30, 60)
    retried = await client.post(
        TOKEN,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh,
            "client_id": CLAUDE_CHAT_CIMD,
            "resource": RESOURCE,
        },
    )
    assert retried.status == 200


# ---- resource indicator exact matching (§7.5, §7.7) ----------------------------------


@pytest.mark.parametrize("resource", [RESOURCE + "/", "https://other.example/api/mcpguard/mcp"])
async def test_authorize_resource_mismatch(client: Any, phone: Phone, resource: str) -> None:
    resp = await client.get(AUTHORIZE, params=_authorize_params(resource=resource))
    assert resp.status == 400
    assert (await resp.json())["error"] == "invalid_target"
    assert phone.sent == []


@pytest.mark.parametrize("resource", [RESOURCE + "/", "https://other.example/api/mcpguard/mcp"])
async def test_code_exchange_resource_mismatch(hass: HomeAssistant, client: Any, resource: str) -> None:
    rt = hass.data[DOMAIN]
    code = rt.store.issue_code(
        client_id=CLAUDE_CHAT_CIMD,
        client_name="Claude",
        profile="claude_chat",
        redirect_uri=CLAUDE_CALLBACK,
        code_challenge=challenge(),
        resource=RESOURCE,
        approved_by=None,
    )
    resp = await client.post(
        TOKEN,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": CLAUDE_CHAT_CIMD,
            "redirect_uri": CLAUDE_CALLBACK,
            "code_verifier": VERIFIER,
            "resource": resource,
        },
    )
    assert resp.status == 400
    assert (await resp.json())["error"] == "invalid_target"


async def test_code_exchange_exact_resource_succeeds(hass: HomeAssistant, client: Any) -> None:
    rt = hass.data[DOMAIN]
    code = rt.store.issue_code(
        client_id=CLAUDE_CHAT_CIMD,
        client_name="Claude",
        profile="claude_chat",
        redirect_uri=CLAUDE_CALLBACK,
        code_challenge=challenge(),
        resource=RESOURCE,
        approved_by=None,
    )
    resp = await client.post(
        TOKEN,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": CLAUDE_CHAT_CIMD,
            "redirect_uri": CLAUDE_CALLBACK,
            "code_verifier": VERIFIER,
            "resource": RESOURCE,
        },
    )
    assert resp.status == 200


async def test_refresh_resource_mismatch_does_not_rotate(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    form = {
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": CLAUDE_CHAT_CIMD,
        "resource": RESOURCE + "/",
    }
    resp = await client.post(TOKEN, data=form)
    assert resp.status == 400
    assert (await resp.json())["error"] == "invalid_target"
    form["resource"] = RESOURCE
    retried = await client.post(TOKEN, data=form)
    assert retried.status == 200


# ---- authorize errors (§7.4, §18, B22) -----------------------------------------------


async def test_authorize_unknown_client_is_invalid_client(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    resp = await client.get(AUTHORIZE, params=_authorize_params(client_id="https://evil.example/cimd"))
    assert resp.status == 400
    assert (await resp.json())["error"] == "invalid_client"
    assert phone.sent == []
    assert hass.data[DOMAIN].requests == {}
    assert not any(r.event == "connection_requested" for r in hass.data[DOMAIN].audit.records)


async def test_authorize_cimd_failure_is_invalid_client(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    with patch("custom_components.mcpguard.http.oauth.fetch_cimd", new=AsyncMock(return_value=None)):
        resp = await client.get(AUTHORIZE, params=_authorize_params())
    assert resp.status == 400
    assert (await resp.json())["error"] == "invalid_client"
    assert phone.sent == []
    assert hass.data[DOMAIN].requests == {}
    assert not any(r.event == "connection_requested" for r in hass.data[DOMAIN].audit.records)
