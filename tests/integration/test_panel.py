"""Admin panel registration, asset serving and panel WebSocket commands (plan §14.4-14.5)."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from custom_components.mcpguard import panel
from custom_components.mcpguard.const import (
    AUTHORIZE,
    AUTHORIZE_STATUS,
    CLAUDE_CALLBACK,
    CLAUDE_CHAT_CIMD,
    CLAUDE_CODE_CIMD,
    DOMAIN,
    MCP_PATH,
)

from ..conftest import BASE, challenge, started


async def _ws_command(ws: Any, payload: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json_auto_id(payload)
    return await ws.receive_json()


async def _non_admin_ws(hass: HomeAssistant, hass_ws_client: Any, hass_read_only_user: Any) -> Any:
    refresh = await hass.auth.async_create_refresh_token(hass_read_only_user, "panel-test")
    token = hass.auth.async_create_access_token(refresh)
    return await hass_ws_client(hass, access_token=token)


async def test_panel_registered_as_admin_custom_panel(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    entry = hass.data[frontend.DATA_PANELS][panel.PANEL_URL]
    assert entry.component_name == "custom"
    assert entry.frontend_url_path == panel.PANEL_URL
    assert entry.sidebar_title == "MCP Guard"
    assert entry.sidebar_icon == "mcpguard:logo"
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
    assert resp.headers["ETag"]
    assert "mcpguard-panel" in await resp.text()

    cached = await client.get(panel.PANEL_JS_PATH, headers={"If-None-Match": resp.headers["ETag"]})
    assert cached.status == 304
    assert await cached.text() == ""
    stale = await client.get(panel.PANEL_JS_PATH, headers={"If-None-Match": '"stale"'})
    assert stale.status == 200

    assert await hass.config_entries.async_unload(guard.entry_id)
    await hass.async_block_till_done()
    assert panel.PANEL_URL not in hass.data[frontend.DATA_PANELS]
    assert DOMAIN not in hass.data
    missing = await client.get(panel.PANEL_JS_PATH)
    assert missing.status == 404
    assert panel.ICONS_JS_PATH not in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls


async def test_logo_icon_set_loaded_on_every_page(hass: HomeAssistant, guard: MockConfigEntry, client: Any) -> None:
    """The sidebar and entities use "mcpguard:logo", so its icon set loads with the frontend."""
    assert panel.ICONS_JS_PATH in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
    resp = await client.get(panel.ICONS_JS_PATH)
    assert resp.status == 200
    body = await resp.text()
    assert "customIcons" in body and "logo" in body
    assert "http://" not in body and "https://" not in body
    assert (await client.get(f"/api/{DOMAIN}/panel/other.js")).status == 404


async def test_panel_asset_missing_file_returns_404(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    monkeypatch.setitem(panel.ASSETS, panel.PANEL_JS_PATH, "missing.js")
    resp = await client.get(panel.PANEL_JS_PATH)
    assert resp.status == 404
    assert resp.headers["Cache-Control"] == "no-cache"


async def test_panel_bundle_is_self_contained(client: Any) -> None:
    resp = await client.get(panel.PANEL_JS_PATH)
    body = await resp.text()
    assert "http://" not in body
    assert "https://" not in body
    assert "fetch(" not in body
    assert "unsafeHTML" not in body
    assert "unsafeSVG" not in body


async def test_panel_registration_survives_reload(hass: HomeAssistant, guard: MockConfigEntry, client: Any) -> None:
    assert await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    entry = hass.data[frontend.DATA_PANELS][panel.PANEL_URL]
    assert entry.require_admin is True
    assert entry.config["_panel_custom"]["module_url"] == panel.PANEL_JS_PATH
    resp = await client.get(panel.PANEL_JS_PATH)
    assert resp.status == 200


async def test_panel_commands_require_admin(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any, hass_read_only_user: Any
) -> None:
    ws = await _non_admin_ws(hass, hass_ws_client, hass_read_only_user)
    commands: list[dict[str, Any]] = [
        {"type": f"{DOMAIN}/status"},
        {"type": f"{DOMAIN}/profiles/list"},
        {"type": f"{DOMAIN}/connections/list"},
        {"type": f"{DOMAIN}/connections/revoke", "connection_id": "c_missing"},
        {"type": f"{DOMAIN}/connections/set_profile", "connection_id": "c_missing", "profile": "claude_chat"},
        {"type": f"{DOMAIN}/connections/requests/list"},
        {"type": f"{DOMAIN}/connections/requests/decide", "request_id": "r_missing", "decision": "approve"},
        {"type": f"{DOMAIN}/tokens/create_static", "name": "Bot", "profile": "log_agent"},
        {"type": f"{DOMAIN}/audit/query"},
        {"type": f"{DOMAIN}/policy/get"},
        {"type": f"{DOMAIN}/policy/save", "yaml": "profiles: {}", "validate_only": True},
        {"type": f"{DOMAIN}/policy/entities", "profile": "claude_chat"},
        {"type": f"{DOMAIN}/labels/apply", "entity_ids": ["light.a"], "role": None},
        {"type": f"{DOMAIN}/subscribe"},
    ]
    for payload in commands:
        result = await _ws_command(ws, payload)
        assert result["success"] is False, payload
        assert result["error"]["code"] == "unauthorized", payload


async def test_status_reports_url_kill_switch_and_repairs(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    ws = await hass_ws_client(hass)
    for issue_id in list(ir.async_get(hass).issues):  # start from a clean slate
        ir.async_delete_issue(hass, *issue_id)
    status = (await _ws_command(ws, {"type": f"{DOMAIN}/status"}))["result"]
    assert status == {
        "connector_url": BASE + MCP_PATH,
        "kill_switch": "switch.mcpguard_enabled",
        "enabled": True,
        "mode": "open",
        "mode_entity": "select.mcpguard_mode",
        "quiet_hours": None,
        "unlock_hours": 2,
        "policy_valid": True,
        "issues": [],
    }

    # The panel follows a renamed kill switch, reports it off, and lists open repairs.
    er.async_get(hass).async_update_entity("switch.mcpguard_enabled", new_entity_id="switch.ai_access")
    await hass.async_block_till_done()
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.ai_access"}, blocking=True)
    ir.async_create_issue(
        hass,
        DOMAIN,
        "no_approvers",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="no_approvers",
    )
    status = (await _ws_command(ws, {"type": f"{DOMAIN}/status"}))["result"]
    assert (status["kill_switch"], status["enabled"], status["issues"]) == ("switch.ai_access", False, ["no_approvers"])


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

    unknown = await _ws_command(ws, {"type": f"{DOMAIN}/policy/entities", "profile": "missing"})
    assert unknown["success"] is False
    assert unknown["error"]["code"] == "invalid_profile"

    rt.policy = None
    rt.policy_error = "broken options"
    rejected = await _ws_command(ws, {"type": f"{DOMAIN}/profiles/list"})
    assert rejected["success"] is False
    assert rejected["error"]["code"] == "invalid_policy"
    assert "broken options" in rejected["error"]["message"]
    preview = await _ws_command(ws, {"type": f"{DOMAIN}/policy/entities", "profile": "claude_chat"})
    assert preview["success"] is False
    assert preview["error"]["code"] == "invalid_policy"
    assert "broken options" in preview["error"]["message"]


async def test_static_token_name_is_trimmed_and_sanitized(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    rt = hass.data[DOMAIN]
    ws = await hass_ws_client(hass)
    command = f"{DOMAIN}/tokens/create_static"
    blank = await _ws_command(ws, {"type": command, "name": "   ", "profile": "log_agent"})
    assert blank["success"] is False
    assert blank["error"]["code"] == "invalid_name"
    assert not any(c.kind == "static" for c in rt.store.connections.values())

    created = await _ws_command(ws, {"type": command, "name": "  Nightly\nBot\u202e  ", "profile": "log_agent"})
    assert created["success"] is True
    conn = rt.store.connections[created["result"]["connection_id"]]
    assert conn.client_name == "Nightly Bot"


async def test_connections_list_and_revoke(hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any) -> None:
    rt = hass.data[DOMAIN]
    ws = await hass_ws_client(hass)
    created = await _ws_command(ws, {"type": f"{DOMAIN}/tokens/create_static", "name": "Bot", "profile": "log_agent"})
    conn_id = created["result"]["connection_id"]
    listed = await _ws_command(ws, {"type": f"{DOMAIN}/connections/list"})
    assert [c["id"] for c in listed["result"]["connections"]] == [conn_id]
    assert "token" not in listed["result"]["connections"][0]

    revoked = await _ws_command(ws, {"type": f"{DOMAIN}/connections/revoke", "connection_id": conn_id})
    assert revoked["success"] is True
    again = await _ws_command(ws, {"type": f"{DOMAIN}/connections/revoke", "connection_id": conn_id})
    assert again["success"] is False
    assert again["error"]["code"] == "not_found"
    listed = await _ws_command(ws, {"type": f"{DOMAIN}/connections/list"})
    assert listed["result"]["connections"] == []
    assert any(r.event == "connection_revoked" and r.connection_id == conn_id for r in rt.audit.records)


@pytest.mark.usefixtures("cimd")
async def test_connection_request_decided_in_panel(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any, hass_ws_client: Any
) -> None:
    rt = hass.data[DOMAIN]
    resp = await client.get(
        AUTHORIZE,
        params={
            "response_type": "code",
            "client_id": CLAUDE_CHAT_CIMD,
            "redirect_uri": CLAUDE_CALLBACK,
            "code_challenge": challenge(),
            "code_challenge_method": "S256",
            "state": "s",
        },
    )
    assert resp.status == 200
    request_id, cookie = await started(resp)
    req = rt.requests[request_id]
    ws = await hass_ws_client(hass)
    listed = await _ws_command(ws, {"type": f"{DOMAIN}/connections/requests/list"})
    assert [r["id"] for r in listed["result"]["requests"]] == [request_id]
    assert listed["result"]["requests"][0]["words"] == req.words

    decided = await _ws_command(
        ws,
        {"type": f"{DOMAIN}/connections/requests/decide", "request_id": request_id, "decision": "approve"},
    )
    assert decided["success"] is True
    assert decided["result"]["status"] == "approved"
    status = await client.get(AUTHORIZE_STATUS, params={"id": request_id}, headers=cookie)
    assert (await status.json())["state"] == "approved"

    again = await _ws_command(
        ws,
        {"type": f"{DOMAIN}/connections/requests/decide", "request_id": request_id, "decision": "reject"},
    )
    assert again["success"] is False
    assert again["error"]["code"] == "not_found"
    listed = await _ws_command(ws, {"type": f"{DOMAIN}/connections/requests/list"})
    assert listed["result"]["requests"] == []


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

    prompt = await rt.broker.create("test", "Title", "Message", ttl=60)
    event = await ws.receive_json()
    assert event["type"] == "event"
    assert event["event"]["kind"] == "prompt"
    assert event["event"]["prompt_id"] == prompt.id
    assert event["event"]["state"] == "pending"


async def test_subscribe_cleanup_on_unload_sends_reload(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    rt = hass.data[DOMAIN]
    audit_before = len(rt.audit._listeners)
    broker_before = len(rt.broker._listeners)
    ws = await hass_ws_client(hass)
    sub = await _ws_command(ws, {"type": f"{DOMAIN}/subscribe"})
    assert sub["success"] is True
    assert len(rt.audit._listeners) == audit_before + 1
    assert len(rt.broker._listeners) == broker_before + 1

    assert await hass.config_entries.async_unload(guard.entry_id)
    await hass.async_block_till_done()
    event = await ws.receive_json()
    assert event["type"] == "event"
    assert event["event"] == {"kind": "reload"}
    assert rt.audit._listeners == []
    assert rt.broker._listeners == []

    # The client can still acknowledge its subscription without an error.
    unsub = await _ws_command(ws, {"type": "unsubscribe_events", "subscription": sub["id"]})
    assert unsub["success"] is True


async def test_audit_query_tool_filter_and_facets(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    from custom_components.mcpguard.audit import FACET_LIMIT, AuditRecord

    rt = hass.data[DOMAIN]
    rt.audit.records.extend(
        [
            AuditRecord(event="tool_call", tool="whoami", client="Claude", decision="allow", outcome="ok"),
            AuditRecord(event="tool_call", tool="get_state", client="Claude Code", decision="allow", outcome="ok"),
            *(
                AuditRecord(event="tool_call", tool=f"junk_{i:03}", client="Claude", outcome="unknown_tool")
                for i in range(80)
            ),
        ]
    )
    ws = await hass_ws_client(hass)
    result = (await _ws_command(ws, {"type": f"{DOMAIN}/audit/query", "tool": "get_state"}))["result"]
    assert [r["client"] for r in result["records"]] == ["Claude Code"]
    facets = result["facets"]
    assert facets["clients"] == ["Claude", "Claude Code"]
    assert len(facets["tools"]) == FACET_LIMIT  # junk names cannot flood the menu
    assert "get_state" in facets["tools"]


def _rows(result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row[0]: dict(zip(result["columns"], row, strict=True)) for row in result["rows"]}


async def test_policy_entities_explain_every_entity(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    reg = er.async_get(hass)

    def add(entity_id: str, labels: set[str] | None = None, **kw: Any) -> None:
        domain, object_id = entity_id.split(".")
        reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id, **kw)
        if labels:
            reg.async_update_entity(entity_id, labels=labels)
        hass.states.async_set(entity_id, "on")

    ws = await hass_ws_client(hass)
    request = {"type": f"{DOMAIN}/policy/entities", "profile": "claude_chat"}
    before = (await _ws_command(ws, request))["result"]["hidden"]  # the test HA's own entities (zone.home, ...)
    add("light.desk", {"ai_control"})
    add("lock.front", {"ai_read"})  # always-denied domain
    add("switch.rack", {"ai_control", "ai_never"})  # AI never wins
    add("light.unlabelled")
    add("light.hidden", {"ai_read"}, hidden_by=er.RegistryEntryHider.USER)
    preview = (await _ws_command(ws, request))["result"]
    rows = _rows(preview)
    assert [e for e, r in rows.items() if r["read"] != "deny"] == ["light.desk"]
    assert rows["light.desk"]["control"] == "allow" and rows["light.desk"]["control_rule"] == "label:ai_control"
    assert rows["light.desk"]["ai"] == ["ai_control"]
    assert rows["lock.front"]["read_rule"] == "denied_domain"
    assert rows["switch.rack"]["read_rule"] == "never_label"
    assert rows["light.unlabelled"]["read_rule"] == "unlabelled"
    assert "light.hidden" not in rows
    added = {k: v - before.get(k, 0) for k, v in preview["hidden"].items()}
    assert {k: v for k, v in added.items() if v} == {
        "denied_domain": 1,
        "never_label": 1,
        "unlabelled": 1,
        "ha_hidden": 1,
    }
    assert before["mcpguard"] == 5  # the kill switch, the mode select and three sensors
