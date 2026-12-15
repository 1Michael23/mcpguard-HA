"""OAuth with phone consent, the MCP endpoint and read tools in a test HA (plan §20.2, §20.3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er, issue_registry as ir

from custom_components.mcpguard.const import (
    ASM_WELL_KNOWN,
    AUTHORIZE,
    CLAUDE_CALLBACK,
    CLAUDE_CHAT_CIMD,
    CLAUDE_CODE_CIMD,
    DOMAIN,
    MAX_BODY,
    MCP_PATH,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
    REVOKE,
    TEXT,
    TOKEN,
)
from custom_components.mcpguard.store import TokenStore

from ..conftest import BASE, RESOURCE, Phone, call, challenge, connect, rpc, started, tap

pytestmark = pytest.mark.usefixtures("cimd")


def _entity(hass: HomeAssistant, entity_id: str, state: str, labels: set[str] | None = None, **attrs: Any) -> None:
    domain, object_id = entity_id.split(".")
    reg = er.async_get(hass)
    entry = reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    assert entry.entity_id == entity_id
    if labels:
        reg.async_update_entity(entity_id, labels=labels)
    hass.states.async_set(entity_id, state, attrs)


@pytest.fixture
async def home(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    area = ar.async_get(hass).async_create("Office")
    _entity(
        hass,
        "light.office_lamp",
        "on",
        {"ai_control"},
        brightness=128,
        friendly_name="Office lamp",
        entity_picture="/x?token=1",
    )
    er.async_get(hass).async_update_entity("light.office_lamp", area_id=area.id)
    _entity(hass, "switch.heater", "off", {"ai_ask"}, friendly_name="Heater\u202e evil")
    _entity(hass, "sensor.temp", "21.5", {"ai_read"}, unit_of_measurement="°C", device_class="temperature")
    _entity(hass, "switch.rack", "on", {"ai_control", "ai_never"}, friendly_name="Rack")
    _entity(hass, "lock.front_door", "locked", {"ai_control"})
    _entity(hass, "light.hidden", "on", set())  # unlabelled → invisible
    hass.states.async_set("light.yaml_only", "on")  # no registry entry, no labels → invisible


# ---- metadata (§7.3) ------------------------------------------------------------------


async def test_metadata(client: Any, hass: HomeAssistant) -> None:
    for path in (PRM_WELL_KNOWN, PRM_FALLBACK):
        prm = await (await client.get(path)).json()
        assert prm["resource"] == RESOURCE
        assert prm["authorization_servers"] == [BASE + "/api/mcpguard"]
    asm = await (await client.get(ASM_WELL_KNOWN)).json()
    assert asm["issuer"] == BASE + "/api/mcpguard"
    assert asm["client_id_metadata_document_supported"] is True
    assert asm["code_challenge_methods_supported"] == ["S256"]
    assert "registration_endpoint" not in asm  # no DCR
    assert not hass.data[DOMAIN].metadata_fallback  # our route wins (M0 C2)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "metadata_fallback") is None


async def test_unauthenticated_401_points_at_metadata(client: Any) -> None:
    resp = await rpc(client, None, "initialize")
    assert resp.status == 401
    assert resp.headers["WWW-Authenticate"] == f'Bearer resource_metadata="{BASE}{PRM_WELL_KNOWN}"'


# ---- consent flow (§7.6) ----------------------------------------------------------------


async def test_full_flow_and_initialize(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    assert tokens["access_token"].startswith("mcpg_at_")
    assert tokens["refresh_token"].startswith("mcpg_rt_")
    assert tokens["expires_in"] == 3600
    # The phone saw the two-word code and an unlock-required Approve action.
    prompt = phone.sent[0]
    assert "Code: " in prompt["message"]
    approve = prompt["data"]["actions"][0]
    assert approve["action"].startswith("MCPGUARD_CONNECT_APPROVE_") and approve["authenticationRequired"]

    resp = await rpc(client, tokens["access_token"], "initialize", {"protocolVersion": "2025-11-25"})
    body = await resp.json()
    assert body["result"]["protocolVersion"] == "2025-11-25"
    assert body["result"]["capabilities"] == {"tools": {"listChanged": False}}
    assert "whoami" in body["result"]["instructions"]
    assert resp.headers["Cache-Control"] == "no-store"


async def test_claude_code_loopback_any_port(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    """M0 C5: metadata lists port-less loopback URIs; the client uses an ephemeral port."""
    tokens = await connect(
        hass, client, phone, client_id=CLAUDE_CODE_CIMD, redirect_uri="http://localhost:53682/callback"
    )
    conn = hass.data[DOMAIN].store.authenticate(tokens["access_token"])
    assert (conn.client_name, conn.profile) == ("Claude Code", "claude_code")


async def test_status_requires_binding_cookie(
    hass: HomeAssistant, client: Any, phone: Phone, hass_client_no_auth
) -> None:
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
    request_id, _cookie = await started(resp)
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    other = await hass_client_no_auth()  # a different browser, no cookie
    status = await other.get("/api/mcpguard/oauth/authorize/status", params={"id": request_id})
    assert status.status == 404


async def test_reject_on_phone(hass: HomeAssistant, client: Any, phone: Phone) -> None:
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
    request_id, cookie = await started(resp)
    tap(hass, phone.last_action("REJECT"), phone.user_id)
    await hass.async_block_till_done()
    status = await client.get("/api/mcpguard/oauth/authorize/status", params={"id": request_id}, headers=cookie)
    assert (await status.json())["state"] == "rejected"


async def test_tap_from_non_approver_ignored(
    hass: HomeAssistant, client: Any, phone: Phone, hass_read_only_user
) -> None:
    """§13.6 check 3 (and B17: an automation-fired event has no user)."""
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
    request_id, cookie = await started(resp)
    tap(hass, phone.last_action("APPROVE"), hass_read_only_user.id)
    tap(hass, phone.last_action("APPROVE"), None)
    await hass.async_block_till_done()
    status = await client.get("/api/mcpguard/oauth/authorize/status", params={"id": request_id}, headers=cookie)
    assert (await status.json())["state"] == "pending"
    rt = hass.data[DOMAIN]
    assert sum(r.event == "approval_rejected_invalid" for r in rt.audit.records) == 2


async def test_replayed_tap_ignored(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    """B16: a used nonce cannot approve again."""
    await connect(hass, client, phone)
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    assert any(r.event == "approval_rejected_invalid" for r in hass.data[DOMAIN].audit.records)


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"client_id": "https://evil.example/cimd"}, "not allowed"),  # B22
        ({"redirect_uri": "https://evil.example/cb"}, "Redirect URI"),  # B23
        ({"code_challenge_method": "plain"}, "PKCE"),
        ({"state": ""}, "state"),
        ({"resource": "https://other.example/api/mcpguard/mcp"}, "resource"),
        ({"scope": "mcp admin"}, "scope"),
    ],
)
async def test_authorize_rejections(client: Any, phone: Phone, override: dict[str, str], reason: str) -> None:
    params = {
        "response_type": "code",
        "client_id": CLAUDE_CHAT_CIMD,
        "redirect_uri": CLAUDE_CALLBACK,
        "code_challenge": challenge(),
        "code_challenge_method": "S256",
        "state": "s",
        **override,
    }
    resp = await client.get(AUTHORIZE, params=params)
    assert resp.status == 400
    assert reason in await resp.text()
    assert phone.sent == []  # nothing reaches the phone (B22)


async def test_open_request_limit(client: Any, phone: Phone) -> None:
    params = {
        "response_type": "code",
        "client_id": CLAUDE_CHAT_CIMD,
        "redirect_uri": CLAUDE_CALLBACK,
        "code_challenge": challenge(),
        "code_challenge_method": "S256",
        "state": "s",
    }
    for _ in range(3):
        assert (await client.get(AUTHORIZE, params=params)).status == 200
    assert (await client.get(AUTHORIZE, params=params)).status == 429
    assert len(phone.sent) == 3


# ---- tokens (§7.7) -----------------------------------------------------------------------


async def test_code_single_use_and_pkce(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    rt = hass.data[DOMAIN]
    code = rt.store.issue_code(
        client_id=CLAUDE_CHAT_CIMD,
        client_name="Claude",
        profile="claude_chat",
        redirect_uri=CLAUDE_CALLBACK,
        code_challenge=challenge(),
        resource=None,
        approved_by=None,
    )
    form = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": CLAUDE_CHAT_CIMD,
        "redirect_uri": CLAUDE_CALLBACK,
        "code_verifier": "wrong-" + "y" * 40,
    }
    assert (await (await client.post(TOKEN, data=form)).json())["error"] == "invalid_grant"
    form["code_verifier"] = "verifier-" + "x" * 40
    assert (await client.post(TOKEN, data=form)).status == 400  # already consumed


async def test_refresh_rotation_and_reuse_revokes(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    """B24."""
    tokens = await connect(hass, client, phone)
    form = {
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": CLAUDE_CHAT_CIMD,
        "resource": RESOURCE,
    }
    new = await (await client.post(TOKEN, data=form)).json()
    assert new["refresh_token"] != tokens["refresh_token"]
    assert (await rpc(client, new["access_token"], "ping")).status == 200
    reuse = await client.post(TOKEN, data=form)
    assert (await reuse.json())["error"] == "invalid_grant"
    assert (await rpc(client, new["access_token"], "ping")).status == 401  # whole connection revoked


async def test_refresh_wrong_client(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    form = {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"], "client_id": CLAUDE_CODE_CIMD}
    assert (await client.post(TOKEN, data=form)).status == 400


async def test_tokens_survive_restart(hass: HomeAssistant, client: Any, phone: Phone, guard: MockConfigEntry) -> None:
    """M0 C4b: a restart must not log clients out."""
    tokens = await connect(hass, client, phone)
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    assert (await rpc(client, tokens["access_token"], "ping")).status == 200
    form = {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"], "client_id": CLAUDE_CHAT_CIMD}
    assert (await client.post(TOKEN, data=form)).status == 200


async def test_revoke_endpoint(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    assert (await client.post(REVOKE, data={"token": tokens["refresh_token"]})).status == 200
    assert (await rpc(client, tokens["access_token"], "ping")).status == 401
    assert (await client.post(REVOKE, data={"token": "nonsense"})).status == 200


# ---- MCP protocol (§8) ----------------------------------------------------------------------


async def test_protocol_methods(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    # M0 C4: probe with the 2026-07-28 header must get -32601, not an HTTP error.
    resp = await client.post(
        MCP_PATH,
        json={"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {}},
        headers={"Authorization": f"Bearer {token}", "MCP-Protocol-Version": "2026-07-28"},
    )
    assert resp.status == 200
    assert (await resp.json())["error"]["code"] == -32601
    init = await (await rpc(client, token, "initialize", {"protocolVersion": "2099-01-01"})).json()
    assert init["result"]["protocolVersion"] == "2025-11-25"
    note = await client.post(
        MCP_PATH,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert note.status == 202
    assert (await (await rpc(client, token, "ping")).json())["result"] == {}
    batch = await client.post(
        MCP_PATH, json=[{"jsonrpc": "2.0", "id": 1, "method": "ping"}], headers={"Authorization": f"Bearer {token}"}
    )
    assert (await batch.json())["error"]["code"] == -32600
    bad = await client.post(MCP_PATH, data=b"{nope", headers={"Authorization": f"Bearer {token}"})
    assert (await bad.json())["error"]["code"] == -32700
    assert (await client.get(MCP_PATH)).status == 405


async def test_tools_list(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    tools = (await (await rpc(client, token, "tools/list")).json())["result"]["tools"]
    names = {t["name"] for t in tools}
    assert names == {"whoami", "list_entities", "get_state", "get_history", "list_areas"}
    for t in tools:
        assert t["annotations"]["readOnlyHint"] is True
        assert t["inputSchema"]["additionalProperties"] is False


async def test_client_info_does_not_change_identity(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    """B28: identity comes from the OAuth client ID only."""
    token = (await connect(hass, client, phone))["access_token"]
    await rpc(
        client,
        token,
        "initialize",
        {"protocolVersion": "2025-11-25", "clientInfo": {"name": "claude-code", "version": "9"}},
    )
    who = await call(client, token, "whoami")
    assert who["structuredContent"]["client"] == "Claude"
    assert who["structuredContent"]["profile"] == "claude_chat"


# ---- read tools (§9, §12) -----------------------------------------------------------------


@pytest.mark.usefixtures("home")
async def test_read_tools(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]

    who = (await call(client, token, "whoami"))["structuredContent"]
    assert who["read"] == {"entities": 3, "domains": ["light", "sensor", "switch"]}
    assert (who["control"]["allow"], who["control"]["ask"]) == (1, 1)
    assert who["approvals"]["available"] is True

    listed = (await call(client, token, "list_entities"))["structuredContent"]
    rows = {r["entity_id"]: r for r in listed["entities"]}
    assert set(rows) == {"light.office_lamp", "sensor.temp", "switch.heater"}  # P5, I2
    assert rows["light.office_lamp"]["control"] == "allow"
    assert rows["light.office_lamp"]["area"] == "Office"
    assert rows["switch.heater"]["control"] == "ask"
    assert rows["switch.heater"]["name"] == "Heater evil"  # bidi override stripped (§12.3)
    assert rows["sensor.temp"]["control"] == "deny"

    office = (await call(client, token, "list_entities", {"area": "office"}))["structuredContent"]
    assert [r["entity_id"] for r in office["entities"]] == ["light.office_lamp"]
    ctl = (await call(client, token, "list_entities", {"verb": "control"}))["structuredContent"]
    assert {r["entity_id"] for r in ctl["entities"]} == {"light.office_lamp", "switch.heater"}

    got = (
        await call(
            client,
            token,
            "get_state",
            {
                "entity_ids": [
                    "LIGHT.Office_Lamp",
                    "switch.rack",
                    "lock.front_door",
                    "light.hidden",
                    "light.nope",
                    "light.yaml_only",
                ]
            },
        )
    )["structuredContent"]
    assert [s["entity_id"] for s in got["states"]] == ["light.office_lamp"]
    assert got["states"][0]["attributes"] == {"brightness": 128}  # entity_picture dropped
    assert got["not_visible"] == 5  # denied and missing look the same (B14, P5)

    areas = (await call(client, token, "list_areas"))["structuredContent"]
    assert areas == {
        "floors": [{"name": None, "areas": [{"area_id": "office", "name": "Office", "visible_entities": 1}]}]
    }

    hist = (await call(client, token, "get_history", {"entity_id": "switch.rack"}))["structuredContent"]
    assert hist["not_visible"] == 1 and hist["points"] == []


@pytest.mark.usefixtures("home")
async def test_tool_errors(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    unknown = await rpc(client, token, "tools/call", {"name": "control", "arguments": {"action": "turn_on"}})
    body = await unknown.json()  # not in M1
    assert body["error"] == {"code": -32602, "message": "unknown tool"}
    assert "result" not in body
    bad = await call(client, token, "get_state", {"entity_ids": ["all"]})  # B1
    assert bad["isError"] is True
    extra = await call(client, token, "list_entities", {"sneaky": 1})
    assert extra["isError"] is True
    template = await call(client, token, "get_state", {"entity_ids": ["{{ states }}"]})  # B9
    assert template["isError"] is True


@pytest.mark.usefixtures("home")
async def test_get_state_limits_after_normalisation(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    ids = [f"light.entity_{i}" for i in range(20)]
    boundary = await call(client, token, "get_state", {"entity_ids": [",".join(ids)]})
    assert not boundary.get("isError")
    assert boundary["structuredContent"] == {"states": [], "not_visible": 20}
    over = await call(client, token, "get_state", {"entity_ids": [",".join([*ids, "light.extra"])]})
    assert over["isError"] is True


@pytest.mark.usefixtures("home")
async def test_kill_switch(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.mcpguard_enabled"}, blocking=True)
    res = await call(client, token, "list_entities")
    assert res["isError"] and res["structuredContent"]["reason"] == "disabled"
    # B25: the kill switch is invisible to agents.
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.mcpguard_enabled"}, blocking=True)
    got = (await call(client, token, "get_state", {"entity_ids": ["switch.mcpguard_enabled"]}))["structuredContent"]
    assert got == {"states": [], "not_visible": 1}


@pytest.mark.usefixtures("home")
async def test_every_call_audited(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    """P6."""
    token = (await connect(hass, client, phone))["access_token"]
    rt = hass.data[DOMAIN]
    before = sum(r.event == "tool_call" for r in rt.audit.records)
    await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    unknown = await rpc(client, token, "tools/call", {"name": "control", "arguments": {}})
    assert (await unknown.json())["error"]["code"] == -32602
    calls = [r for r in rt.audit.records if r.event == "tool_call"][before:]
    assert [(r.tool, r.outcome) for r in calls] == [("get_state", "ok"), ("control", "unknown_tool")]
    assert calls[0].resolved_entities == ["light.office_lamp"]
    assert calls[0].client == "Claude" and calls[0].duration_ms is not None


@pytest.mark.usefixtures("home")
async def test_policy_invalid_and_missing_profile_are_denials(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    rt = hass.data[DOMAIN]
    conn = rt.store.authenticate(token)
    assert conn is not None
    conn.profile = "missing_profile"
    missing = await call(client, token, "whoami")
    assert missing["isError"] is True
    assert missing["structuredContent"] == {"decision": "deny", "reason": "profile_missing"}
    assert missing["content"][0]["text"] == TEXT["deny"]
    conn.profile = "claude_chat"
    rt.policy = None
    invalid = await call(client, token, "whoami")
    assert invalid["isError"] is True
    assert invalid["structuredContent"] == {"decision": "deny", "reason": "policy_invalid"}
    assert invalid["content"][0]["text"] == TEXT["deny"]
    calls = [r for r in rt.audit.records if r.event == "tool_call"][-2:]
    assert [(r.tool, r.decision, r.outcome) for r in calls] == [
        ("whoami", "deny", "denied"),
        ("whoami", "deny", "denied"),
    ]


async def test_tool_not_visible_to_profile_is_unknown(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    from dataclasses import replace

    token = (await connect(hass, client, phone))["access_token"]
    rt = hass.data[DOMAIN]
    profile = rt.policy.profiles["claude_chat"]
    rt.policy = replace(
        rt.policy,
        profiles={**rt.policy.profiles, "claude_chat": replace(profile, tools=frozenset({"whoami"}))},
    )
    listed = await (await rpc(client, token, "tools/list")).json()
    assert [t["name"] for t in listed["result"]["tools"]] == ["whoami"]
    resp = await rpc(client, token, "tools/call", {"name": "list_entities", "arguments": {}})
    body = await resp.json()
    assert body["error"] == {"code": -32602, "message": "unknown tool"}
    assert "result" not in body


@pytest.mark.usefixtures("home")
async def test_audit_flush_failure_denies_without_running_tool(
    hass: HomeAssistant, client: Any, phone: Phone, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace

    from custom_components.mcpguard.mcp.tools import TOOLS

    token = (await connect(hass, client, phone))["access_token"]
    rt = hass.data[DOMAIN]

    async def fail_save(data: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(rt.audit._store, "async_save", fail_save)
    ran = False
    original = TOOLS["get_state"].handler

    async def spy(ctx: Any, args: Any, rec: Any) -> dict[str, Any]:
        nonlocal ran
        ran = True
        return await original(ctx, args, rec)

    monkeypatch.setitem(TOOLS, "get_state", replace(TOOLS["get_state"], handler=spy))
    resp = await rpc(
        client, token, "tools/call", {"name": "get_state", "arguments": {"entity_ids": ["light.office_lamp"]}}
    )
    assert resp.status == 200
    result = (await resp.json())["result"]
    assert result["isError"] is True
    assert result["structuredContent"] == {"decision": "deny", "reason": "audit_unavailable"}
    assert ran is False
    last = rt.audit.records[-1]
    assert (last.tool, last.decision, last.outcome) == ("get_state", "deny", "audit_unavailable")


async def test_no_store_on_all_mcp_responses(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    from custom_components.mcpguard.runtime import RateLimiter

    for method_name in ("get", "delete", "put", "patch", "head"):
        no_method = await getattr(client, method_name)(MCP_PATH)
        assert no_method.status == 405
        assert no_method.headers["Cache-Control"] == "no-store"
    unauthenticated = await rpc(client, None, "ping")
    assert unauthenticated.status == 401
    assert unauthenticated.headers["Cache-Control"] == "no-store"

    token = (await connect(hass, client, phone))["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    parse = await client.post(MCP_PATH, data=b"{nope", headers=headers)
    assert parse.status == 400
    assert parse.headers["Cache-Control"] == "no-store"
    batch = await client.post(MCP_PATH, json=[{"jsonrpc": "2.0", "id": 1, "method": "ping"}], headers=headers)
    assert batch.status == 200
    assert batch.headers["Cache-Control"] == "no-store"
    too_large = await client.post(MCP_PATH, data=b"x" * (MAX_BODY + 1), headers=headers)
    assert too_large.status == 413
    assert too_large.headers["Cache-Control"] == "no-store"
    note = await client.post(MCP_PATH, json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=headers)
    assert note.status == 202
    assert note.headers["Cache-Control"] == "no-store"
    ok = await rpc(client, token, "ping")
    assert ok.status == 200
    assert ok.headers["Cache-Control"] == "no-store"
    unknown = await rpc(client, token, "tools/call", {"name": "nope"})
    assert unknown.status == 200
    assert unknown.headers["Cache-Control"] == "no-store"

    rt = hass.data[DOMAIN]
    old_limiter = rt.limit_mcp_conn
    rt.limit_mcp_conn = RateLimiter(0, 60)
    try:
        limited = await rpc(client, token, "ping")
    finally:
        rt.limit_mcp_conn = old_limiter
    assert limited.status == 429
    assert limited.headers["Cache-Control"] == "no-store"


# ---- P1 and HA's IP bans (§17.1) --------------------------------------------------------


async def test_bad_tokens_never_ban(hass: HomeAssistant, client: Any) -> None:
    """B27 / M0 C6: 20 bad, missing and stale tokens; the ban threshold is 2 in this test HA."""
    from homeassistant.components.http.ban import KEY_BAN_MANAGER, KEY_FAILED_LOGIN_ATTEMPTS

    for i in range(20):
        token = None if i % 3 == 0 else f"mcpg_at_bogus{i}"
        assert (await rpc(client, token, "ping")).status == 401
    app = hass.http.app
    assert sum(app[KEY_FAILED_LOGIN_ATTEMPTS].values()) == 0
    assert app[KEY_BAN_MANAGER].ip_bans_lookup == {}
    assert (await client.get(PRM_WELL_KNOWN)).status == 200  # a banned IP would get 403 here


@pytest.fixture
def ban_file(hass: HomeAssistant) -> Any:
    """HA persists bans to ip_bans.yaml in the shared test config dir: remove it afterwards."""
    import os

    path = hass.config.path("ip_bans.yaml")
    yield path
    if os.path.exists(path):
        os.remove(path)


@pytest.mark.usefixtures("ban_file")
async def test_ban_check_is_not_vacuous(hass: HomeAssistant, client: Any) -> None:
    """Control for B27: HA's own raised 401s do ban at this threshold, so B27 can fail."""
    from homeassistant.components.http.ban import KEY_BAN_MANAGER
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "api", {})
    for _ in range(2):
        await client.get("/api/states", headers={"Authorization": "Bearer bogus"})
    assert hass.http.app[KEY_BAN_MANAGER].ip_bans_lookup != {}
    assert (await client.get(PRM_WELL_KNOWN)).status == 403


async def test_ha_token_rejected_on_mcp(hass: HomeAssistant, client: Any, hass_access_token: str) -> None:
    """B20."""
    assert (await rpc(client, hass_access_token, "ping")).status == 401


async def test_guard_token_rejected_by_ha(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    """B21 / P1."""
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "api", {})
    token = (await connect(hass, client, phone))["access_token"]
    resp = await client.get("/api/states", headers={"Authorization": f"Bearer {token}"})
    assert resp.status == 401


async def test_unloaded_endpoints_404(hass: HomeAssistant, client: Any, guard: MockConfigEntry) -> None:
    await hass.config_entries.async_unload(guard.entry_id)
    assert (await client.get(PRM_WELL_KNOWN)).status == 404
    assert (await client.get(MCP_PATH)).status == 404
    resp = await rpc(client, "x", "ping")
    assert resp.status == 404
    assert resp.headers["Cache-Control"] == "no-store"


async def test_unload_survives_persistence_failure(
    hass: HomeAssistant, client: Any, guard: MockConfigEntry, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = hass.data[DOMAIN]

    async def fail(*args: Any, **kwargs: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(rt.audit, "async_flush", fail)
    monkeypatch.setattr(rt.store, "async_save", fail)
    assert await hass.config_entries.async_unload(guard.entry_id) is True
    assert DOMAIN not in hass.data


async def test_remove_entry_removes_system_user_and_stores(
    hass: HomeAssistant, client: Any, phone: Phone, guard: MockConfigEntry
) -> None:
    tokens = await connect(hass, client, phone)
    user_id = guard.data["system_user_id"]
    await hass.config_entries.async_remove(guard.entry_id)
    await hass.async_block_till_done()
    assert await hass.auth.async_get_user(user_id) is None
    assert DOMAIN not in hass.data
    reloaded = TokenStore(hass)
    await reloaded.async_load()
    assert reloaded.connections == {}
    assert reloaded.tokens == {}
    assert reloaded.authenticate(tokens["access_token"]) is None


@pytest.mark.usefixtures("home")
async def test_history_positive_path(
    hass: HomeAssistant, client: Any, phone: Phone, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    now = datetime.now(UTC).replace(microsecond=0)
    eid = "light.office_lamp"
    raw = {
        eid: [
            {"state": "on", "last_changed": (now - timedelta(minutes=30)).isoformat()},
            {"s": "22.5", "lu": (now - timedelta(minutes=10)).timestamp()},
        ]
    }
    captured: dict[str, Any] = {}

    def fake_history(*args: Any, **kwargs: Any) -> dict[str, Any]:
        captured["args"] = args
        captured["kwargs"] = kwargs
        return raw

    class FakeRecorder:
        async def async_add_executor_job(self, func: Any, *args: Any) -> Any:
            return func(*args)

    monkeypatch.setattr(hass.config, "components", set(hass.config.components) | {"recorder"})
    monkeypatch.setattr("homeassistant.components.recorder.get_instance", lambda _hass: FakeRecorder())
    monkeypatch.setattr("homeassistant.components.recorder.history.get_significant_states", fake_history)
    result = await call(client, token, "get_history", {"entity_id": "LIGHT.Office_Lamp", "hours": 1})
    assert result["structuredContent"] == {
        "entity_id": eid,
        "points": [
            {"t": (now - timedelta(minutes=30)).isoformat(), "state": "on"},
            {"t": (now - timedelta(minutes=10)).isoformat(), "state": 22.5},
        ],
    }
    assert captured["kwargs"]["no_attributes"] is True
    assert captured["args"][3] == [eid]
    rt = hass.data[DOMAIN]
    rec = [r for r in rt.audit.records if r.event == "tool_call"][-1]
    assert rec.resolved_entities == [eid]


async def test_metadata_fallback_when_shadowed(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    from custom_components.mcpguard import _check_prm_route

    rt = hass.data[DOMAIN]
    with patch("custom_components.mcpguard.PRM_WELL_KNOWN", "/.well-known/oauth-protected-resource/api/other"):
        await _check_prm_route(hass, rt)
    assert rt.metadata_fallback
    assert rt.resource_metadata_url == BASE + PRM_FALLBACK
    assert ir.async_get(hass).async_get_issue(DOMAIN, "metadata_fallback") is not None
