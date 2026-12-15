"""The `control` tool (plan §9.6, §11) beyond the bypass cases in tests/bypass."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.mcpguard.const import CONF_PROFILES, CONF_SYSTEM_USER, DOMAIN
from custom_components.mcpguard.policy.engine import Limits

from ..conftest import Phone, call, connect, control

pytestmark = pytest.mark.usefixtures("cimd")


def _entity(hass: HomeAssistant, eid: str, state: str, labels: set[str], **attrs: Any) -> None:
    domain, object_id = eid.split(".")
    reg = er.async_get(hass)
    reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    reg.async_update_entity(eid, labels=labels)
    hass.states.async_set(eid, state, attrs)


@pytest.fixture
async def token(hass: HomeAssistant, guard: MockConfigEntry, client: Any, phone: Phone) -> str:
    _entity(hass, "light.desk", "off", {"ai_control"}, min_color_temp_kelvin=2700, max_color_temp_kelvin=6500)
    _entity(hass, "fan.ceiling", "off", {"ai_control"})
    _entity(hass, "climate.hall", "heat", {"ai_control"}, min_temp=7, max_temp=30, hvac_modes=["off", "heat"])
    _entity(hass, "switch.heater", "off", {"ai_ask"})
    _entity(hass, "sensor.temp", "21", {"ai_read"})
    return str((await connect(hass, client, phone))["access_token"])


def _last(hass: HomeAssistant) -> Any:
    return next(r for r in reversed(hass.data[DOMAIN].audit.records) if r.tool == "control")


async def test_allowed_call_is_explicit_and_attributed(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any, token: str, services: list[ServiceCall]
) -> None:
    got = await control(client, token, "turn_on", {"entity_id": ["fan.ceiling", "light.desk"]})
    assert got["structuredContent"]["status"] == "done"
    assert got["structuredContent"]["entities"] == ["fan.ceiling", "light.desk"]
    # P2/I4: one call per domain, an explicit entity list and nothing else; I3: never toggle.
    assert [(c.domain, c.service, c.data) for c in services] == [
        ("fan", "turn_on", {"entity_id": ["fan.ceiling"]}),
        ("light", "turn_on", {"entity_id": ["light.desk"]}),
    ]
    user_id = guard.data[CONF_SYSTEM_USER]
    assert {c.context.user_id for c in services} == {user_id}  # §7.9
    rec = _last(hass)
    assert (rec.decision, rec.outcome, rec.resolved_entities) == ("allow", "ok", ["fan.ceiling", "light.desk"])
    assert len(rec.detail["target_hash"]) == 64
    assert rec.idempotency_key == "key-00000001"


async def test_values_reach_the_service(client: Any, token: str, services: list[ServiceCall]) -> None:
    for i, (action, eid, value, field) in enumerate(
        (
            ("set_brightness", "light.desk", 40, "brightness_pct"),
            ("set_color_temp", "light.desk", 3000, "color_temp_kelvin"),
            ("set_temperature", "climate.hall", 20.5, "temperature"),
            ("set_hvac_mode", "climate.hall", "off", "hvac_mode"),
            ("set_percentage", "fan.ceiling", 0, "percentage"),
        )
    ):
        got = await control(client, token, action, {"entity_id": [eid]}, key=f"value-key-{i}", value=value)
        assert got["structuredContent"]["status"] == "done", got
        assert services[-1].data == {"entity_id": [eid], field: value}


async def test_wrong_domain_and_missing_value_rejected(client: Any, token: str, services: list[ServiceCall]) -> None:
    wrong = await control(client, token, "set_temperature", {"entity_id": ["light.desk"]}, value=20)
    assert wrong["isError"] is True and "does not apply to light" in wrong["structuredContent"]["error"]
    missing = await control(client, token, "set_brightness", {"entity_id": ["light.desk"]}, key="missing-value")
    assert "value is required" in missing["structuredContent"]["error"]
    extra = await control(client, token, "turn_on", {"entity_id": ["light.desk"]}, key="extra-value", value=5)
    assert "takes no value" in extra["structuredContent"]["error"]
    assert services == []


async def test_denials(hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]) -> None:
    read_only = await control(client, token, "turn_on", {"entity_id": ["sensor.temp"]}, key="read-only")
    assert read_only["structuredContent"]["status"] == "denied"
    unknown = await control(client, token, "turn_on", {"entity_id": ["light.nope"]}, key="unknown-id")
    assert unknown["structuredContent"] == read_only["structuredContent"]  # same answer as a denial (B30)
    assert _last(hass).rule == "unresolved"
    malformed = await control(client, token, "turn_on", {"area_id": ["all"]}, key="malformed")
    assert malformed["isError"] is True
    assert services == []


async def test_control_denied_when_read_denied(
    hass: HomeAssistant,
    guard: MockConfigEntry,
    client: Any,
    token: str,
    services: list[ServiceCall],
    hass_ws_client: Any,
) -> None:
    """§12.1: control only applies to visible entities; a denied read denies control."""
    _entity(hass, "light.closet", "off", {"ai_control"})
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": f"{DOMAIN}/policy/get"})
    policy = (await ws.receive_json())["result"]["policy"]
    policy[CONF_PROFILES]["claude_chat"]["read"] = {"allow": {"labels": ["ai_read"]}}
    await ws.send_json_auto_id({"type": f"{DOMAIN}/policy/save", "policy": policy})
    saved = await ws.receive_json()
    assert saved["success"] is True and saved["result"]["saved"] is True
    await hass.async_block_till_done()  # the options update reloads the entry

    got = await control(client, token, "turn_on", {"entity_id": ["light.closet"]})
    assert got["structuredContent"]["status"] == "denied"
    assert _last(hass).rule == "read_denied"
    assert services == []


async def test_ask_is_refused_until_proposals_exist(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    got = await control(client, token, "turn_on", {"entity_id": ["switch.heater"]})
    assert got["structuredContent"]["reason"] == "needs_approval"
    assert (_last(hass).decision, _last(hass).outcome) == ("ask", "approval_unavailable")
    assert services == []


async def test_static_token_never_asks(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    for conn in hass.data[DOMAIN].store.connections.values():
        conn.kind = "static"  # §7.8: static tokens pass allow_ask=False
    got = await control(client, token, "turn_on", {"entity_id": ["switch.heater"]})
    assert got["structuredContent"]["reason"] == "policy"
    assert _last(hass).decision == "deny"


async def test_kill_switch(hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]) -> None:
    hass.data[DOMAIN].enabled = False
    got = await control(client, token, "turn_on", {"entity_id": ["light.desk"]})
    assert got["isError"] is True and got["structuredContent"]["reason"] == "disabled"
    assert services == []


async def test_control_rate_limit_per_profile(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    rt = hass.data[DOMAIN]
    rt.policy = replace(rt.policy, limits=Limits(control_calls_per_hour=2))
    for i in range(2):
        assert (await control(client, token, "turn_on", {"entity_id": ["light.desk"]}, key=f"limit-key-{i}"))[
            "structuredContent"
        ]["status"] == "done"
    third = await control(client, token, "turn_on", {"entity_id": ["light.desk"]}, key="limit-key-2")
    assert third["structuredContent"]["reason"] == "rate_limited"
    # A replay of an earlier key is not a new call, so it is not limited.
    replay = await control(client, token, "turn_on", {"entity_id": ["light.desk"]}, key="limit-key-0")
    assert replay["structuredContent"]["status"] == "done"
    assert _last(hass).outcome == "replay"
    assert len(services) == 2


async def test_service_error_is_reported(hass: HomeAssistant, client: Any, token: str) -> None:
    async def broken(call: ServiceCall) -> None:
        raise HomeAssistantError("device offline")

    hass.services.async_register("light", "turn_off", broken)
    got = await control(client, token, "turn_off", {"entity_id": ["light.desk"]})
    assert got["isError"] is True
    assert got["structuredContent"]["status"] == "error"
    assert got["structuredContent"]["message"] == "device offline"
    assert _last(hass).outcome == "service_error"


async def test_unexpected_service_failure_records_what_ran(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    async def broken(call: ServiceCall) -> None:
        raise RuntimeError("integration bug")

    hass.services.async_register("light", "turn_on", broken)  # fan runs first, then light fails
    got = await control(client, token, "turn_on", {"entity_id": ["fan.ceiling", "light.desk"]})
    assert got["isError"] is True
    assert got["structuredContent"]["status"] == "error"
    assert got["structuredContent"]["entities"] == ["fan.ceiling"]
    assert "integration bug" not in got["structuredContent"]["message"]  # internals stay in the log
    rec = _last(hass)
    assert (rec.decision, rec.outcome) == ("allow", "service_error")
    # The key is remembered: a retry replays the error and never runs the fan twice.
    again = await control(client, token, "turn_on", {"entity_id": ["fan.ceiling", "light.desk"]})
    assert again["structuredContent"] == got["structuredContent"]
    assert [c.domain for c in services] == ["fan"]


async def test_log_agent_has_no_control(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any, token: str, services: list[ServiceCall]
) -> None:
    for conn in hass.data[DOMAIN].store.connections.values():
        conn.profile = "log_agent"
    got = await call(client, token, "whoami")
    assert "control" not in got["structuredContent"]["tools"]
    assert got["structuredContent"]["control"]["available"] is False
