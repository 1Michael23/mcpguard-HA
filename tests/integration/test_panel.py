"""Admin panel registration, asset serving and panel WebSocket commands (plan §14.4-14.5)."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.components import frontend
from homeassistant.core import HomeAssistant

from custom_components.mcpguard import panel
from custom_components.mcpguard.const import CLAUDE_CHAT_CIMD, CLAUDE_CODE_CIMD, DOMAIN


async def _ws_command(ws: Any, payload: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json_auto_id(payload)
    return await ws.receive_json()


async def test_panel_registered_as_admin_custom_panel(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    entry = hass.data[frontend.DATA_PANELS][panel.PANEL_URL]
    assert entry.component_name == "custom"
    assert entry.frontend_url_path == panel.PANEL_URL
    assert entry.sidebar_title == "MCP Guard"
    assert entry.sidebar_icon == "mdi:shield-key"
    assert entry.require_admin is True
    assert entry.config["_panel_custom"] == {
        "name": "mcpguard-panel",
        "embed_iframe": False,
        "trust_external": False,
        "handle_safe_area": False,
        "module_url": panel.PANEL_JS_PATH,
    }


async def test_panel_asset_served_and_removed_on_unload(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any
) -> None:
    resp = await client.get(panel.PANEL_JS_PATH)
    assert resp.status == 200
    assert resp.headers["Content-Type"].startswith("text/javascript")
    assert resp.headers["Cache-Control"] == "no-cache"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert "mcpguard-panel" in await resp.text()

    assert await hass.config_entries.async_unload(guard.entry_id)
    await hass.async_block_till_done()
    assert panel.PANEL_URL not in hass.data[frontend.DATA_PANELS]
    missing = await client.get(panel.PANEL_JS_PATH)
    assert missing.status == 404


async def test_profiles_list_and_invalid_policy(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    rt = hass.data[DOMAIN]
    ws = await hass_ws_client(hass)
    result = await _ws_command(ws, {"type": f"{DOMAIN}/profiles/list"})
    assert result["success"] is True
    profiles = {p["name"]: p for p in result["result"]["profiles"]}
    assert {"claude_chat", "claude_code", "log_agent"} <= profiles.keys()
    assert profiles["claude_chat"]["ask_tier"] is True
    assert profiles["log_agent"]["ask_tier"] is False
    assert profiles["claude_chat"]["tools"] == sorted(profiles["claude_chat"]["tools"])
    clients = {c["client_id"]: c for c in result["result"]["clients"]}
    assert clients[CLAUDE_CHAT_CIMD] == {
        "client_id": CLAUDE_CHAT_CIMD,
        "name": "Claude chat",
        "profile": "claude_chat",
    }
    assert clients[CLAUDE_CODE_CIMD]["profile"] == "claude_code"

    rt.policy = None
    rt.policy_error = "broken options"
    rejected = await _ws_command(ws, {"type": f"{DOMAIN}/profiles/list"})
    assert rejected["success"] is False
    assert rejected["error"]["code"] == "invalid_policy"
    assert "broken options" in rejected["error"]["message"]


async def test_subscribe_forwards_live_events(hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any) -> None:
    rt = hass.data[DOMAIN]
    ws = await hass_ws_client(hass)
    sub = await _ws_command(ws, {"type": f"{DOMAIN}/subscribe"})
    assert sub["success"] is True

    rt.audit.event("connection_created", client="Claude chat", detail={"kind": "oauth"})
    event = await ws.receive_json()
    assert event["type"] == "event"
    assert event["event"]["kind"] == "audit"
    assert event["event"]["audit_event"] == "connection_created"
    assert event["event"]["decision"] is None

    hass.bus.async_fire(
        f"{DOMAIN}_connection",
        {"connection_id": "c_test", "client": "Claude chat", "change": "revoked"},
    )
    await hass.async_block_till_done()
    event = await ws.receive_json()
    assert event["type"] == "event"
    assert event["event"] == {
        "kind": "connection",
        "connection_id": "c_test",
        "client": "Claude chat",
        "change": "revoked",
    }

    hass.bus.async_fire(
        f"{DOMAIN}_decision",
        {"proposal_id": "p_test", "client": "Claude chat", "decision": "allow", "entities": ["light.kitchen"]},
    )
    await hass.async_block_till_done()
    event = await ws.receive_json()
    assert event["type"] == "event"
    assert event["event"]["kind"] == "decision"
    assert event["event"]["proposal_id"] == "p_test"
    assert event["event"]["entities"] == ["light.kitchen"]
