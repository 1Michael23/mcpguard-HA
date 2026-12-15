"""In-process checks for the M0 spike (run: `cd spike && pytest`).

These prove the spike's own mechanics and the HA-internal facts that do not
need Nabu Casa, a phone or Claude: route precedence (C2/C3), ban behaviour
(C6), the OAuth + MCP round trip, and the approval-event checks (C8 logic).
"""

from __future__ import annotations

import base64
import hashlib
import re
from typing import Any
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import pytest

from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from custom_components.mcpguard_spike import _collect_facts
from custom_components.mcpguard_spike.const import (
    ASM_WELL_KNOWN,
    CLAUDE_CHAT_CIMD,
    DOMAIN,
    MCP_PATH,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
)
from custom_components.mcpguard_spike.prompts import Approver

BASE = "https://spike.example"
REDIRECT = "https://claude.ai/api/mcp/auth_callback"
CIMD_DOC = {
    "client_id": CLAUDE_CHAT_CIMD,
    "client_name": "Claude",
    "redirect_uris": [REDIRECT],
    "token_endpoint_auth_method": "none",
}

# Store debounce, prompt expiry and notification-clear timers outlive a test by design.
pytestmark = pytest.mark.parametrize("expected_lingering_timers", [True])


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    return None


@pytest.fixture
async def spike(hass: HomeAssistant) -> Any:
    assert await async_setup_component(
        hass, "http", {"http": {"ip_ban_enabled": True, "login_attempts_threshold": 2}}
    )
    assert await async_setup_component(hass, "auth", {})
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: {"base_url": BASE, "access_token_ttl": 60}})
    await hass.async_block_till_done()
    return hass.data[DOMAIN]


@pytest.fixture
async def client(spike: Any, hass_client_no_auth: Any) -> Any:
    return await hass_client_no_auth()


def _pkce() -> tuple[str, str]:
    verifier = "v" * 20 + "erifier-0123456789-abcdefghijklmnop"
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


# ---- C2 / C3: routing --------------------------------------------------------


async def test_route_winners(hass: HomeAssistant, spike: Any) -> None:
    facts = await _collect_facts(hass, spike)
    winners = facts["route_winners"]
    assert winners[PRM_WELL_KNOWN]["resource"] == PRM_WELL_KNOWN, winners
    assert winners[ASM_WELL_KNOWN]["resource"] == ASM_WELL_KNOWN, winners
    # HA's own catch-all still owns everything else under the prefix.
    assert "{resource_path" in str(winners["/.well-known/oauth-protected-resource/api/mcp"]["resource"])
    assert facts["mcp_lib_importable"] in (True, False)


async def test_metadata_documents(client: Any) -> None:
    for path in (PRM_WELL_KNOWN, PRM_FALLBACK):
        resp = await client.get(path)
        assert resp.status == 200, path
        body = await resp.json()
        assert body["resource"] == BASE + MCP_PATH
        assert body["authorization_servers"] == [BASE + "/api/mcpguard"]

    resp = await client.get(ASM_WELL_KNOWN)
    assert resp.status == 200
    asm = await resp.json()
    assert asm["issuer"] == BASE + "/api/mcpguard"
    assert asm["client_id_metadata_document_supported"] is True
    assert "registration_endpoint" not in asm

    resp = await client.get("/.well-known/oauth-authorization-server")
    assert resp.status == 200
    assert (await resp.json())["authorization_endpoint"].endswith("/auth/authorize")


# ---- C6: 401s must not feed HA's ban machinery --------------------------------


async def test_mcp_401_does_not_count_as_failed_login(client: Any) -> None:
    with patch("homeassistant.components.http.ban.process_wrong_login", AsyncMock()) as wrong_login:
        for i in range(12):
            resp = await client.post(
                MCP_PATH,
                json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
                headers={"Authorization": f"Bearer mcpg_at_bogus{i}"},
            )
            assert resp.status == 401
            header = resp.headers["WWW-Authenticate"]
            assert f'resource_metadata="{BASE}{PRM_WELL_KNOWN}"' in header
            assert 'error="invalid_token"' in header
        assert wrong_login.await_count == 0

        # Control: an HA-auth view with a bad token *does* reach the ban hook,
        # proving the patch above would have caught a regression.
        resp = await client.get("/api/mcpguard/spike/report", headers={"Authorization": "Bearer nope"})
        assert resp.status == 401
        assert wrong_login.await_count == 1


# ---- C4 mechanics: OAuth + MCP round trip -------------------------------------


async def _authorize(client: Any, spike: Any, challenge: str, client_id: str = CLAUDE_CHAT_CIMD) -> tuple[Any, str, str]:
    resp = await client.get(
        "/api/mcpguard/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": REDIRECT,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": "st4te",
            "scope": "mcp",
            "resource": BASE + MCP_PATH,
        },
    )
    text = await resp.text()
    match = re.search(r"data-id='(r_[^']+)'", text)
    cookie = resp.cookies.get("mcpg_bind")
    return resp, (match.group(1) if match else ""), (cookie.value if cookie else "")


async def test_oauth_and_mcp_round_trip(hass: HomeAssistant, spike: Any, client: Any, aioclient_mock: Any) -> None:
    aioclient_mock.get(CLAUDE_CHAT_CIMD, json=CIMD_DOC)
    verifier, challenge = _pkce()

    resp, rid, binding = await _authorize(client, spike, challenge)
    assert resp.status == 200
    assert resp.headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert rid and binding

    status_url = f"/api/mcpguard/oauth/authorize/status?id={rid}"
    resp = await client.get(status_url)  # no cookie: refused
    assert resp.status == 404
    resp = await client.get(status_url, headers={"Cookie": f"mcpg_bind={binding}"})
    assert (await resp.json())["state"] == "pending"

    prompt_id = spike.requests[rid].prompt_id
    await hass.services.async_call(DOMAIN, "decide", {"prompt_id": prompt_id, "decision": "approve"}, blocking=True)

    resp = await client.get(status_url, headers={"Cookie": f"mcpg_bind={binding}"})
    status = await resp.json()
    assert status["state"] == "approved"
    redirect = urlsplit(status["redirect"])
    assert f"{redirect.scheme}://{redirect.netloc}{redirect.path}" == REDIRECT
    q = parse_qs(redirect.query)
    assert q["state"] == ["st4te"]
    assert q["iss"] == [BASE + "/api/mcpguard"]
    code = q["code"][0]
    assert code.startswith("mcpg_ac_")

    token_form = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT,
        "client_id": CLAUDE_CHAT_CIMD,
        "code_verifier": verifier,
    }
    resp = await client.post("/api/mcpguard/oauth/token", data=token_form)
    assert resp.status == 200, await resp.text()
    assert resp.headers["Cache-Control"] == "no-store"
    tokens = await resp.json()
    assert tokens["access_token"].startswith("mcpg_at_")
    assert tokens["refresh_token"].startswith("mcpg_rt_")

    resp = await client.post("/api/mcpguard/oauth/token", data=token_form)  # code reuse
    assert resp.status == 400
    assert (await resp.json())["error"] == "invalid_grant"

    auth = {"Authorization": f"Bearer {tokens['access_token']}"}

    async def rpc(method: str, params: dict[str, Any] | None = None, rpc_id: int | None = 1) -> Any:
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if rpc_id is not None:
            msg["id"] = rpc_id
        return await client.post(MCP_PATH, json=msg, headers=auth)

    resp = await rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t"}})
    init = (await resp.json())["result"]
    assert init["protocolVersion"] == "2025-06-18"
    assert "instructions" in init

    resp = await rpc("notifications/initialized", rpc_id=None)
    assert resp.status == 202

    resp = await rpc("tools/list")
    names = {t["name"] for t in (await resp.json())["result"]["tools"]}
    assert names == {"spike_echo", "spike_ask", "spike_wait"}

    resp = await rpc("tools/call", {"name": "spike_echo", "arguments": {}})
    result = (await resp.json())["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["client_id"] == CLAUDE_CHAT_CIMD

    resp = await rpc("nope")
    assert (await resp.json())["error"]["code"] == -32601

    # Refresh rotation, then reuse of the old refresh token revokes the family.
    refresh = {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"], "client_id": CLAUDE_CHAT_CIMD}
    resp = await client.post("/api/mcpguard/oauth/token", data=refresh)
    assert resp.status == 200
    rotated = await resp.json()
    resp = await client.post("/api/mcpguard/oauth/token", data=refresh)
    assert (await resp.json())["error"] == "invalid_grant"
    resp = await client.post(
        MCP_PATH,
        json={"jsonrpc": "2.0", "id": 9, "method": "ping"},
        headers={"Authorization": f"Bearer {rotated['access_token']}"},
    )
    assert resp.status == 401


async def test_unknown_client_rejected_without_prompt(spike: Any, client: Any) -> None:
    _, challenge = _pkce()
    resp, rid, _ = await _authorize(client, spike, challenge, client_id="https://evil.example/cimd")
    assert resp.status == 400
    assert rid == ""
    assert spike.broker.prompts == {}


# ---- C8 logic: approval event verification ------------------------------------


async def test_action_event_checks(hass: HomeAssistant, spike: Any, hass_admin_user: Any, hass_read_only_user: Any) -> None:
    sent: list[dict[str, Any]] = []

    async def fake_notify(call: ServiceCall) -> None:
        sent.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_test_phone", fake_notify)
    approver = Approver("Test phone", "mobile_app_test_phone", hass_admin_user.id, "Android", None)

    with patch.object(spike.broker, "approvers", return_value=[approver]):
        prompt = await spike.broker.create("test", "t", "m")
        actions = sent[0]["data"]["actions"]
        approve_key = actions[0]["action"]
        assert approve_key.startswith("MCPGUARD_APPROVE_")
        assert actions[0]["authenticationRequired"] is True
        assert sent[0]["data"]["tag"] == f"mcpguard-{prompt.id}"

        # Valid nonce, wrong user (an automation or another household member).
        hass.bus.async_fire("mobile_app_notification_action", {"action": approve_key},
                            context=Context(user_id=hass_read_only_user.id))
        await hass.async_block_till_done()
        assert prompt.state == "sent"

        # Right user.
        hass.bus.async_fire("mobile_app_notification_action", {"action": approve_key},
                            context=Context(user_id=hass_admin_user.id))
        await hass.async_block_till_done()
        assert prompt.state == "approved"
        assert sent[-1]["message"].startswith("Approved on Test phone")  # replaced by tag

        # Replay of the same tap is ignored.
        hass.bus.async_fire("mobile_app_notification_action", {"action": approve_key},
                            context=Context(user_id=hass_admin_user.id))
        await hass.async_block_till_done()

    actions_seen = spike.obs.items("event.action")
    assert [a["accepted"] for a in actions_seen] == [False, True, False]
    assert actions_seen[0]["checks"]["3_context_user_is_approver"] is False
    assert actions_seen[2]["checks"]["2_nonce_unused"] is False
    # No raw nonce in the observation log.
    assert approve_key.rsplit("_", 1)[1] not in str(spike.obs.items())
