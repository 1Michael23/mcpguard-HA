"""Shared fixtures: a fake approver phone and a loaded MCP Guard entry."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from custom_components.mcpguard.const import (
    AUTHORIZE,
    AUTHORIZE_STATUS,
    CLAUDE_CALLBACK,
    CLAUDE_CHAT_CIMD,
    CLAUDE_CODE_CIMD,
    CONF_APPROVER_DEVICES,
    CONF_EXTERNAL_URL,
    COOKIE_NAME,
    DOMAIN,
    EVENT_ACTION,
    MCP_PATH,
    TOKEN,
)
from custom_components.mcpguard.policy.presets import ensure_labels
from custom_components.mcpguard.policy.schema import default_policy_options

BASE = "https://guard.example"
RESOURCE = BASE + MCP_PATH
CIMD = {
    CLAUDE_CHAT_CIMD: {
        "client_id": CLAUDE_CHAT_CIMD,
        "client_name": "Claude",
        "redirect_uris": [CLAUDE_CALLBACK],
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code", "refresh_token", "urn:ietf:params:oauth:grant-type:jwt-bearer"],
    },
    CLAUDE_CODE_CIMD: {
        "client_id": CLAUDE_CODE_CIMD,
        "client_name": "Claude Code",
        "redirect_uris": ["http://localhost/callback", "http://127.0.0.1/callback"],
        "token_endpoint_auth_method": "none",
    },
}
VERIFIER = "verifier-" + "x" * 40


def challenge(verifier: str = VERIFIER) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


# Store debounce, prompt expiry and notification-clear timers outlive a test by design.
@pytest.fixture(autouse=True)
def expected_lingering_timers() -> bool:
    return True


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    return None


@pytest.fixture(autouse=True)
def clean_audit_file(hass: HomeAssistant) -> Any:
    """The audit store appends to a real file in the shared test config dir; start each test empty."""
    path = Path(hass.config.path(".storage", f"{DOMAIN}.audit"))
    path.unlink(missing_ok=True)
    yield
    path.unlink(missing_ok=True)


@dataclass
class Phone:
    entry: MockConfigEntry
    user_id: str
    sent: list[dict[str, Any]] = field(default_factory=list)

    def last_action(self, verb: str) -> str:
        for payload in reversed(self.sent):
            for action in payload.get("data", {}).get("actions", []):
                if action["action"].startswith("MCPGUARD_") and f"{verb}_" in action["action"]:
                    return action["action"]
        raise AssertionError(f"no {verb} action sent")


@pytest.fixture
async def phone(hass: HomeAssistant, hass_admin_user: Any) -> Phone:
    entry = MockConfigEntry(
        domain="mobile_app",
        title="Test Phone",
        data={"device_name": "Test Phone", "user_id": hass_admin_user.id, "os_name": "iOS", "app_id": "x"},
    )
    entry.add_to_hass(hass)
    p = Phone(entry=entry, user_id=hass_admin_user.id)

    async def record(call: ServiceCall) -> None:
        p.sent.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_test_phone", record)
    return p


def tap(hass: HomeAssistant, action: str, user_id: str | None) -> None:
    hass.bus.async_fire(EVENT_ACTION, {"action": action}, context=Context(user_id=user_id))


@pytest.fixture
async def guard(hass: HomeAssistant, phone: Phone) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {"http": {"ip_ban_enabled": True, "login_attempts_threshold": 2}})
    labels = await ensure_labels(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="MCP Guard",
        data={CONF_EXTERNAL_URL: BASE, CONF_APPROVER_DEVICES: [phone.entry.entry_id]},
        options=default_policy_options(labels),
    )
    entry.add_to_hass(hass)
    with patch("homeassistant.components.mobile_app.async_setup_entry", return_value=None):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # New installs start Locked (§10.8). Most tests exercise policy, so they start Open;
    # tests of the lock set the mode themselves.
    await hass.services.async_call(
        "select", "select_option", {"entity_id": "select.mcpguard_mode", "option": "open"}, blocking=True
    )
    return entry


@pytest.fixture
def cimd() -> Any:
    async def fake(rt: Any, client_id: str) -> dict[str, Any] | None:
        return CIMD.get(client_id)

    with patch("custom_components.mcpguard.http.oauth.fetch_cimd", side_effect=fake) as m:
        yield m


@pytest.fixture
async def client(guard: MockConfigEntry, hass_client_no_auth: Any) -> Any:
    return await hass_client_no_auth()


async def started(resp: Any) -> tuple[str, dict[str, str]]:
    """Request ID and binding cookie from an authorize page.

    The cookie is `Secure`, which the test client will not send over plain HTTP.
    """
    html = await resp.text()
    request_id = html.split("data-id='")[1].split("'")[0]
    return request_id, {"Cookie": f"{COOKIE_NAME}={resp.cookies[COOKIE_NAME].value}"}


async def connect(
    hass: HomeAssistant,
    client: Any,
    phone: Phone,
    *,
    client_id: str = CLAUDE_CHAT_CIMD,
    redirect_uri: str = CLAUDE_CALLBACK,
) -> dict[str, Any]:
    """Run the whole consent flow and return the token response."""
    resp = await client.get(
        AUTHORIZE,
        params={
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "code_challenge": challenge(),
            "code_challenge_method": "S256",
            "state": "st4te",
            "resource": RESOURCE,
            "scope": "mcp",
        },
    )
    assert resp.status == 200, await resp.text()
    request_id, cookie = await started(resp)
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    status = await client.get(AUTHORIZE_STATUS, params={"id": request_id}, headers=cookie)
    body = await status.json()
    assert body["state"] == "approved", body
    q = parse_qs(urlsplit(body["redirect"]).query)
    assert q["state"] == ["st4te"]
    tok = await client.post(
        TOKEN,
        data={
            "grant_type": "authorization_code",
            "code": q["code"][0],
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "code_verifier": VERIFIER,
            "resource": RESOURCE,
        },
    )
    assert tok.status == 200, await tok.text()
    return await tok.json()


async def rpc(client: Any, token: str | None, method: str, params: dict[str, Any] | None = None, id_: int = 1) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    msg: dict[str, Any] = {"jsonrpc": "2.0", "id": id_, "method": method}
    if params is not None:
        msg["params"] = params
    return await client.post(MCP_PATH, json=msg, headers=headers)


async def call(client: Any, token: str, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    resp = await rpc(client, token, "tools/call", {"name": name, "arguments": arguments or {}})
    assert resp.status == 200, await resp.text()
    return (await resp.json())["result"]


# Every service the `control` tool may call (§9.6), plus ones it must never call (B10, I3).
CONTROL_SERVICES = {
    "light": ("turn_on", "turn_off", "toggle"),
    "switch": ("turn_on", "turn_off", "toggle"),
    "fan": ("turn_on", "turn_off", "set_percentage"),
    "climate": ("turn_on", "turn_off", "set_temperature", "set_hvac_mode", "set_fan_mode"),
    "humidifier": ("turn_on", "turn_off", "set_humidity"),
    "homeassistant": ("turn_on", "turn_off", "toggle"),
    "lock": ("unlock",),
}


@pytest.fixture
def services(hass: HomeAssistant) -> list[ServiceCall]:
    """Fake services that record every call instead of touching devices."""
    seen: list[ServiceCall] = []

    async def record(call: ServiceCall) -> None:
        seen.append(call)

    for domain, names in CONTROL_SERVICES.items():
        for name in names:
            hass.services.async_register(domain, name, record)
    return seen


async def control(
    client: Any, token: str, action: str, target: dict[str, Any], key: str = "key-00000001", **extra: Any
) -> dict[str, Any]:
    return await call(client, token, "control", {"action": action, "target": target, "idempotency_key": key, **extra})


__all__ = ["BASE", "RESOURCE", "Phone", "call", "challenge", "connect", "control", "rpc", "started", "tap"]
