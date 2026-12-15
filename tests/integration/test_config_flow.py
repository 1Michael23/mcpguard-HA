"""Config and options flows (plan §14.1, §14.2)."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import SOURCE_USER, ConfigEntryDisabler
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er, label_registry as lr

from custom_components.mcpguard.config_flow import _device_options
from custom_components.mcpguard.const import (
    CONF_APPROVALS,
    CONF_APPROVER_DEVICES,
    CONF_EXTERNAL_URL,
    CONF_PANEL_APPROVERS,
    DOMAIN,
)
from custom_components.mcpguard.policy.presets import preset_assignments

from ..conftest import Phone, tap


@pytest.fixture(autouse=True)
def no_mobile_app_setup() -> Any:
    with patch("homeassistant.components.mobile_app.async_setup_entry", return_value=None):
        yield


def _registry_entity(hass: HomeAssistant, entity_id: str, **kw: Any) -> None:
    domain, object_id = entity_id.split(".")
    er.async_get(hass).async_get_or_create(domain, "test", object_id, suggested_object_id=object_id, **kw)


async def _to_test_prompt(hass: HomeAssistant, phone: Phone) -> dict[str, Any]:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EXTERNAL_URL: "http://not-https.example"}
    )
    assert result["errors"] == {CONF_EXTERNAL_URL: "invalid_url"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EXTERNAL_URL: "https://abc.ui.nabu.casa/"}
    )
    assert result["step_id"] == "approvers"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_APPROVER_DEVICES: [phone.entry.entry_id]}
    )
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    await _prompt_sent(phone, 1)
    return result


async def _prompt_sent(phone: Phone, count: int) -> None:
    """Wait for the test prompt itself. Not async_block_till_done: that would wait for
    the flow's background task, which waits up to 120 s for a tap."""
    for _ in range(200):
        if sum("actions" in p.get("data", {}) for p in phone.sent) >= count:
            return
        await asyncio.sleep(0)
    raise AssertionError("test prompt not sent")


async def test_full_setup(hass: HomeAssistant, phone: Phone) -> None:
    _registry_entity(hass, "light.desk")
    _registry_entity(hass, "switch.rack_plug", original_device_class="outlet")
    _registry_entity(hass, "switch.firewall_rule")  # integration toggle: read only, never ask (STATUS L1)
    _registry_entity(hass, "switch.printer_camera", entity_category=EntityCategory.CONFIG)
    _registry_entity(hass, "light.status_led", entity_category=EntityCategory.DIAGNOSTIC)
    _registry_entity(hass, "sensor.temp", original_device_class="temperature")
    _registry_entity(hass, "sensor.wifi_signal", original_device_class="signal_strength")
    _registry_entity(hass, "lock.front")
    _registry_entity(hass, "cover.garage", original_device_class="garage")

    result = await _to_test_prompt(hass, phone)
    test = next(p for p in phone.sent if "actions" in p.get("data", {}))
    assert test["data"]["actions"][0]["authenticationRequired"] is True
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["step_id"] == "preset"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"preset": "lights_climate"})
    assert result["step_id"] == "preview"
    assert {k: result["description_placeholders"][k] for k in ("read", "control", "ask")} == {
        "read": "4",
        "control": "1",
        "ask": "1",
    }
    summary = result["description_placeholders"]["summary"]
    assert summary == "ask first: 1 switch · control: 1 light · read: 1 sensor, 1 switch"
    rows = list(result["data_schema"].schema["entities"].options)
    assert rows[:2] == ["switch.rack_plug", "light.desk"]  # risky rows first
    # Untick the rack plug (§6.1).
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"entities": ["light.desk", "sensor.temp"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description_placeholders"]["url"] == "https://abc.ui.nabu.casa/api/mcpguard/mcp"
    entry = result["result"]
    assert entry.data[CONF_EXTERNAL_URL] == "https://abc.ui.nabu.casa"
    await hass.async_block_till_done()

    labels = {lb.name: lb.label_id for lb in lr.async_get(hass).async_list_labels()}
    assert {"AI read", "AI control", "AI ask", "AI never", "AI protected"} <= set(labels)
    reg = er.async_get(hass)
    assert reg.async_get("light.desk").labels == {labels["AI control"]}
    assert reg.async_get("sensor.temp").labels == {labels["AI read"]}
    assert reg.async_get("switch.rack_plug").labels == set()
    assert reg.async_get("switch.firewall_rule").labels == set()  # unticked along with the plug
    assert reg.async_get("switch.printer_camera").labels == set()  # config entities never offered
    assert reg.async_get("light.status_led").labels == set()
    assert reg.async_get("sensor.wifi_signal").labels == set()
    assert reg.async_get("lock.front").labels == set()
    assert reg.async_get("cover.garage").labels == set()
    # The kill switch exists, is on, and carries AI never (§14.3).
    assert hass.states.get("switch.mcpguard_enabled").state == "on"
    assert labels["AI never"] in reg.async_get("switch.mcpguard_enabled").labels
    # §7.9 system user.
    user = await hass.auth.async_get_user(entry.data["system_user_id"])
    assert user.system_generated and not user.is_admin


async def test_test_prompt_rejected_then_retried(hass: HomeAssistant, phone: Phone) -> None:
    result = await _to_test_prompt(hass, phone)
    tap(hass, phone.last_action("REJECT"), phone.user_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["step_id"] == "test_failed"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    await _prompt_sent(phone, 2)
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["step_id"] == "preset"


async def test_invalid_url_rejected_without_credentials(hass: HomeAssistant, phone: Phone) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    for url in (
        "https://user:pass@abc.ui.nabu.casa",
        "https://abc.ui.nabu.casa/path",
        "https://abc.ui.nabu.casa?x=1",
        "https://[::1",
        "http://abc.ui.nabu.casa",
    ):
        invalid = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_EXTERNAL_URL: url})
        assert invalid["errors"] == {CONF_EXTERNAL_URL: "invalid_url"}, url
    valid = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EXTERNAL_URL: "https://abc.ui.nabu.casa"}
    )
    assert valid["step_id"] == "approvers"


async def test_device_options_skip_disabled_and_unowned(hass: HomeAssistant, phone: Phone) -> None:
    disabled = MockConfigEntry(
        domain="mobile_app",
        title="Disabled phone",
        data={"device_name": "Disabled", "user_id": phone.user_id, "os_name": "iOS"},
        disabled_by=ConfigEntryDisabler.USER,
    )
    disabled.add_to_hass(hass)
    unowned = MockConfigEntry(
        domain="mobile_app",
        title="Unowned phone",
        data={"device_name": "Unowned", "os_name": "Android"},
    )
    unowned.add_to_hass(hass)
    # A watch has a Companion entry but no notify service, so it can never receive a prompt (STATUS L2).
    watch = MockConfigEntry(
        domain="mobile_app",
        title="Apple Watch",
        data={"device_name": "<>< Apple Watch", "user_id": phone.user_id, "os_name": "watchOS"},
    )
    watch.add_to_hass(hass)
    assert _device_options(hass) == [{"value": phone.entry.entry_id, "label": "Test Phone (iOS)"}]


async def test_lights_climate_preset_roles(hass: HomeAssistant) -> None:
    """Ask only for smart plugs; never label settings entities (STATUS L1)."""
    _registry_entity(hass, "light.desk")
    _registry_entity(hass, "switch.plug", original_device_class="outlet")
    _registry_entity(hass, "switch.plug_user_class")
    er.async_get(hass).async_update_entity("switch.plug_user_class", device_class="outlet")  # set in the UI
    _registry_entity(hass, "switch.firewall_rule")
    _registry_entity(hass, "switch.wifi_guest", original_device_class="switch")
    _registry_entity(hass, "switch.overtemp_protection", entity_category=EntityCategory.CONFIG)
    _registry_entity(hass, "sensor.temp", original_device_class="temperature")
    _registry_entity(
        hass, "sensor.cpu_temp", original_device_class="temperature", entity_category=EntityCategory.DIAGNOSTIC
    )
    assert preset_assignments(hass, "lights_climate") == {
        "light.desk": "ai_control",
        "switch.plug": "ai_ask",
        "switch.plug_user_class": "ai_ask",
        "switch.firewall_rule": "ai_read",
        "switch.wifi_guest": "ai_read",
        "sensor.temp": "ai_read",
    }
    look = preset_assignments(hass, "look_only")
    assert set(look.values()) == {"ai_read"} and "switch.overtemp_protection" not in look


async def test_no_phone_aborts(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EXTERNAL_URL: "https://abc.ui.nabu.casa"}
    )
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "no_mobile_app"


async def test_options_quiet_hours_validation(hass: HomeAssistant, guard: Any, phone: Phone) -> None:
    result = await hass.config_entries.options.async_init(guard.entry_id)
    base = {
        CONF_APPROVER_DEVICES: [phone.entry.entry_id],
        "expiry_seconds": 300,
        "entities_per_call": 10,
        "control_calls_per_hour": 30,
    }
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**base, "quiet_start": "22:30"})
    assert result["errors"] == {"quiet_start": "invalid_quiet_hours"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "quiet_start": "22:30:00", "quiet_end": "07:00"}
    )
    assert result["errors"] == {"quiet_start": "invalid_quiet_hours"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "quiet_start": "22:30", "quiet_end": "25:00"}
    )
    assert result["errors"] == {"quiet_end": "invalid_quiet_hours"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            **base,
            CONF_PANEL_APPROVERS: [phone.user_id],
            "expiry_seconds": 120,
            "entities_per_call": 5,
            "control_calls_per_hour": 100,
            "quiet_start": "22:30",
            "quiet_end": "07:00",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    rt = hass.data[DOMAIN]
    assert rt.policy is not None and rt.policy.approvals.quiet_hours is not None
    assert rt.entry.data[CONF_PANEL_APPROVERS] == [phone.user_id]
    assert rt.entry.options[CONF_APPROVALS]["expiry_seconds"] == 120
    assert rt.policy.limits.entities_per_call == 5
    assert rt.policy.limits.control_calls_per_hour == 100


async def test_options_requires_approver_device(hass: HomeAssistant, guard: Any, phone: Phone) -> None:
    result = await hass.config_entries.options.async_init(guard.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_APPROVER_DEVICES: [],
            "expiry_seconds": 300,
            "entities_per_call": 10,
            "control_calls_per_hour": 30,
        },
    )
    assert result["errors"] == {CONF_APPROVER_DEVICES: "no_devices"}
    assert result["type"] is FlowResultType.FORM
