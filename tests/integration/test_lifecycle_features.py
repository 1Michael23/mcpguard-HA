"""Lifecycle features: PRM ownership, startup repairs, sensors and diagnostics (§14)."""

from __future__ import annotations

from datetime import timedelta
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
    label_registry as lr,
)
from homeassistant.util import dt as dt_util

from custom_components.mcpguard import _check_approvers, _check_prm_route, _startup_checks
from custom_components.mcpguard.const import (
    AUTHORIZE,
    CLAUDE_CALLBACK,
    CLAUDE_CHAT_CIMD,
    CONF_EXTERNAL_URL,
    DOMAIN,
    PRM_WELL_KNOWN,
)
from custom_components.mcpguard.diagnostics import async_get_config_entry_diagnostics

from ..conftest import BASE, Phone, call, challenge, connect, tap

pytestmark = pytest.mark.usefixtures("cimd")


# ---- §7.2 PRM route ownership ---------------------------------------------------------


async def test_prm_route_requires_our_registered_view(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    rt = hass.data[DOMAIN]
    await _check_prm_route(hass, rt)
    assert rt.metadata_fallback is False
    assert ir.async_get(hass).async_get_issue(DOMAIN, "metadata_fallback") is None

    async def foreign_handler(request: Any) -> Any:
        return None

    fake_match = SimpleNamespace(
        route=SimpleNamespace(
            resource=SimpleNamespace(canonical=PRM_WELL_KNOWN),
            handler=foreign_handler,
        )
    )
    with patch.object(hass.http.app.router, "resolve", new=AsyncMock(return_value=fake_match)):
        await _check_prm_route(hass, rt)
    assert rt.metadata_fallback is True
    assert ir.async_get(hass).async_get_issue(DOMAIN, "metadata_fallback") is not None

    with patch.object(hass.http.app.router, "resolve", new=AsyncMock(side_effect=RuntimeError("resolve failed"))):
        await _check_prm_route(hass, rt)
    assert rt.metadata_fallback is True

    await _check_prm_route(hass, rt)
    assert rt.metadata_fallback is False
    assert ir.async_get(hass).async_get_issue(DOMAIN, "metadata_fallback") is None


# ---- §14.7 startup repairs -------------------------------------------------------------


async def test_unsupported_ha_repair(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    rt = hass.data[DOMAIN]
    with patch("homeassistant.const.__version__", "2026.12.1"):
        await _startup_checks(hass, rt)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "unsupported_ha") is not None

    with patch("homeassistant.const.__version__", "2026.12.2"):
        await _startup_checks(hass, rt)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "unsupported_ha") is None


async def test_no_external_url_repair(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    assert ir.async_get(hass).async_get_issue(DOMAIN, "no_external_url") is None
    hass.config_entries.async_update_entry(guard, data={**guard.data, CONF_EXTERNAL_URL: "http://not-https.example"})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "no_external_url") is not None

    hass.config_entries.async_update_entry(guard, data={**guard.data, CONF_EXTERNAL_URL: BASE})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "no_external_url") is None


async def test_no_approvers_repair_is_stale_aware(hass: HomeAssistant, guard: MockConfigEntry, phone: Phone) -> None:
    rt = hass.data[DOMAIN]
    _check_approvers(hass, rt)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "no_approvers") is None

    phone.entry.modified_at = dt_util.utcnow() - timedelta(days=15)
    _check_approvers(hass, rt)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "no_approvers") is not None

    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone.entry.entry_id,
        identifiers={("mobile_app", phone.entry.entry_id)},
    )
    entity = er.async_get(hass).async_get_or_create("sensor", "mobile_app", "test_phone_battery", device_id=device.id)
    hass.states.async_set(entity.entity_id, "80")
    _check_approvers(hass, rt)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "no_approvers") is None


# ---- §14.3 sensors ---------------------------------------------------------------------


async def test_sensors_track_pending_decisions_and_calls(
    hass: HomeAssistant, client: Any, phone: Phone, guard: MockConfigEntry
) -> None:
    registry = er.async_get(hass)
    never = lr.async_get(hass).async_get_label_by_name("AI never")
    assert never is not None
    for entity_id in (
        "sensor.mcpguard_pending",
        "sensor.mcpguard_last_decision",
        "sensor.mcpguard_calls_today",
    ):
        state = hass.states.get(entity_id)
        assert state is not None
        registry_entry = registry.async_get(entity_id)
        assert registry_entry is not None
        assert never.label_id in registry_entry.labels
        # Entities hang off one service device, so names carry the "MCP Guard" prefix.
        assert registry_entry.device_id is not None
        assert state.attributes["friendly_name"].startswith("MCP Guard ")
    kill = hass.states.get("switch.mcpguard_enabled")
    assert kill is not None and kill.attributes["friendly_name"] == "MCP Guard Enabled"
    kill_entry = registry.async_get("switch.mcpguard_enabled")
    assert kill_entry is not None and kill_entry.device_id is not None
    device = dr.async_get(hass).async_get(kill_entry.device_id)
    assert device is not None and device.entry_type is dr.DeviceEntryType.SERVICE
    assert (DOMAIN, guard.entry_id) in device.identifiers

    assert hass.states.get("sensor.mcpguard_pending").state == "0"
    assert hass.states.get("sensor.mcpguard_last_decision").state == "unknown"
    assert hass.states.get("sensor.mcpguard_calls_today").state == "0"

    params = {
        "response_type": "code",
        "client_id": CLAUDE_CHAT_CIMD,
        "redirect_uri": CLAUDE_CALLBACK,
        "code_challenge": challenge(),
        "code_challenge_method": "S256",
        "state": "s",
    }
    resp = await client.get(AUTHORIZE, params=params)
    assert resp.status == 200
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mcpguard_pending").state == "1"

    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mcpguard_pending").state == "0"

    tokens = await connect(hass, client, phone)
    await call(client, tokens["access_token"], "get_state", {"entity_ids": ["light.missing"]})
    await hass.async_block_till_done()
    calls = hass.states.get("sensor.mcpguard_calls_today")
    assert calls.state == "1"
    assert calls.attributes["by_decision"] == {"allow": 1}
    last = hass.states.get("sensor.mcpguard_last_decision")
    assert last.state == "allow"
    assert last.attributes["decision"] == "allow"
    assert last.attributes["client"] == "Claude"
    assert last.attributes["proposal_id"] is None
    assert last.attributes["time"]
    # The audit record itself says allow, so the panel's "Allowed" filter finds reads.
    allowed = hass.data[DOMAIN].audit.query(decision="allow")
    assert [(r["tool"], r["outcome"]) for r in allowed] == [("get_state", "ok")]

    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.mcpguard_enabled"}, blocking=True)
    await call(client, tokens["access_token"], "get_state", {"entity_ids": ["light.missing"]})
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.mcpguard_enabled"}, blocking=True)
    await hass.async_block_till_done()
    calls = hass.states.get("sensor.mcpguard_calls_today")
    assert calls.state == "2"
    assert calls.attributes["by_decision"] == {"allow": 1, "deny": 1}
    assert hass.states.get("sensor.mcpguard_last_decision").state == "deny"

    # The sensor follows the audit log, so another allowed call flips it back.
    await call(client, tokens["access_token"], "get_state", {"entity_ids": ["light.missing"]})
    await hass.async_block_till_done()
    calls = hass.states.get("sensor.mcpguard_calls_today")
    assert calls.state == "3"
    assert calls.attributes["by_decision"] == {"allow": 2, "deny": 1}
    last = hass.states.get("sensor.mcpguard_last_decision")
    assert last.state == "allow"
    assert last.attributes["proposal_id"] is None

    # A test prompt is not a pending proposal; an open proposal is.
    rt = hass.data[DOMAIN]
    await rt.broker.create("test", "Title", "Message", ttl=60)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mcpguard_pending").state == "0"
    await rt.broker.create("proposal", "Title", "Message", ttl=60)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mcpguard_pending").state == "1"


# ---- §14.8 diagnostics -----------------------------------------------------------------


async def test_diagnostics_redacts_secrets(
    hass: HomeAssistant, client: Any, phone: Phone, guard: MockConfigEntry
) -> None:
    tokens = await connect(hass, client, phone)
    await call(client, tokens["access_token"], "get_state", {"entity_ids": ["light.office_lamp"]})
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
    await hass.async_block_till_done()

    rt = hass.data[DOMAIN]
    request = next(iter(rt.requests.values()))
    rt.audit.event(
        "tool_call",
        tool="control",
        decision="ask",
        args={"entity_id": "light.office_lamp", "note": f"token {tokens['access_token']}"},
        detail={
            "friendly_name": "Office Lamp",
            "words": request.words,
            "note": f"Bearer {tokens['access_token']}",
            "ip": "203.0.113.7",
        },
    )
    diagnostics = await async_get_config_entry_diagnostics(hass, guard)
    dumped = json.dumps(diagnostics, default=str)
    assert diagnostics["entry"]["options"]
    assert diagnostics["policy"]["valid"] is True
    assert diagnostics["counts"]["connections"] == 1
    assert diagnostics["counts"]["pending_requests"] == 1
    assert diagnostics["recent_decisions"]
    assert "**REDACTED**" in dumped
    assert "127.0.0.1" not in dumped
    assert "203.0.113.7" not in dumped
    assert "Office Lamp" not in dumped
    assert "light.office_lamp" not in dumped
    assert tokens["access_token"] not in dumped
    for token_hash in rt.store.tokens:
        assert token_hash not in dumped
    for prompt in rt.broker.prompts.values():
        assert prompt.nonce_hash not in dumped
    for request in rt.requests.values():
        assert request.binding_hash not in dumped
        assert request.words not in dumped
