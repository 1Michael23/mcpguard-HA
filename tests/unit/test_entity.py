"""Shared "MCP Guard" service device and own-entity protection (plan §14.3)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, call

import pytest

from homeassistant.components.homeassistant.const import DATA_EXPOSED_ENTITIES
from homeassistant.components.homeassistant.exposed_entities import KNOWN_ASSISTANTS
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.util import dt as dt_util

from custom_components.mcpguard.const import DOMAIN, LABEL_NAMES, LABEL_NEVER, NAME, VERSION
from custom_components.mcpguard.entity import protect_own_entity, service_device_info
from custom_components.mcpguard.select import ModeSelect
from custom_components.mcpguard.sensor import CallsTodaySensor, LastDecisionSensor, PendingSensor
from custom_components.mcpguard.switch import EnabledSwitch


def make_entry(entry_id: str = "cfg1") -> Any:
    """A config entry whose runtime has just what the entity constructors read."""
    runtime = SimpleNamespace(
        enabled=True,
        enabled_listeners=[],
        mode="locked",
        mode_listeners=[],
        requests={},
        broker=SimpleNamespace(prompts={}),
        audit=SimpleNamespace(records=[]),
    )
    return SimpleNamespace(entry_id=entry_id, runtime_data=runtime)


class FakeLabelRegistry:
    def __init__(self, label: Any | None) -> None:
        self._label = label
        self.looked_up: list[str] = []

    def async_get_label_by_name(self, name: str) -> Any:
        self.looked_up.append(name)
        return self._label


class FakeEntityRegistry:
    def __init__(self, entry: Any | None) -> None:
        self._entry = entry
        self.updates: list[tuple[str, set[str]]] = []

    def async_get(self, entity_id: str) -> Any:
        return self._entry

    def async_update_entity(self, entity_id: str, *, labels: set[str]) -> None:
        self.updates.append((entity_id, labels))


def patch_registries(
    monkeypatch: pytest.MonkeyPatch, labels_reg: FakeLabelRegistry, entities_reg: FakeEntityRegistry
) -> None:
    monkeypatch.setattr("homeassistant.helpers.label_registry.async_get", lambda _hass: labels_reg)
    monkeypatch.setattr("homeassistant.helpers.entity_registry.async_get", lambda _hass: entities_reg)


# ---- §14.3 service device ---------------------------------------------------------------


def test_service_device_info_identity_and_absence_of_extra_branding() -> None:
    info = service_device_info(make_entry("cfg1"))
    assert info.identifiers == {(DOMAIN, "cfg1")}
    assert info.name == NAME
    assert info.entry_type == DeviceEntryType.SERVICE
    assert info.sw_version == VERSION
    # One shared service device: no per-entity model or manufacturer branding.
    assert not isinstance(info.model, str)
    assert not isinstance(info.manufacturer, str)


# ---- fixed entity ids -------------------------------------------------------------------


def test_own_entities_preset_entity_ids_and_share_the_service_device() -> None:
    entry = make_entry("cfg1")
    switch = EnabledSwitch(entry)
    mode = ModeSelect(entry)
    sensors = (PendingSensor(entry), LastDecisionSensor(entry), CallsTodaySensor(entry))

    assert switch.entity_id == "switch.mcpguard_enabled"
    assert mode.entity_id == "select.mcpguard_mode"
    assert [sensor.entity_id for sensor in sensors] == [
        "sensor.mcpguard_pending",
        "sensor.mcpguard_last_decision",
        "sensor.mcpguard_calls_today",
    ]

    device_info = service_device_info(entry)
    for entity in (switch, mode, *sensors):
        assert entity.device_info == device_info
        assert entity.has_entity_name is True
        # `{entry_id}_{translation key}`: stable across restarts.
        assert entity.unique_id == f"cfg1_{entity.translation_key}"
    # The preset entity_ids (asserted above) are never prefixed with the device name.
    assert switch.is_on is True  # runtime.enabled
    assert mode.current_option == "locked"  # runtime.mode


def test_sensor_constructors_read_runtime_state() -> None:
    prompts = {
        "p1": SimpleNamespace(open=True, kind="proposal"),
        "p2": SimpleNamespace(open=True, kind="proposal"),
        "p3": SimpleNamespace(open=False, kind="proposal"),
    }
    requests = {"r1": SimpleNamespace(status="pending"), "r2": SimpleNamespace(status="done")}
    record = SimpleNamespace(
        decision="allow",
        proposal_id="p1",
        client="Claude chat",
        ts=dt_util.utcnow().isoformat(),  # today: counted by CallsTodaySensor
        event="tool_call",
        outcome="ok",
    )
    runtime = SimpleNamespace(
        enabled=True,
        enabled_listeners=[],
        mode="open",
        mode_listeners=[],
        requests=requests,
        broker=SimpleNamespace(prompts=prompts),
        audit=SimpleNamespace(records=[record]),
    )
    entry = SimpleNamespace(entry_id="cfg1", runtime_data=runtime)

    assert PendingSensor(entry).native_value == 3  # 2 open proposals + 1 pending request
    last = LastDecisionSensor(entry)
    assert last.native_value == "allow"
    assert last.extra_state_attributes["decision"] == "allow"
    assert last.extra_state_attributes["client"] == "Claude chat"
    calls = CallsTodaySensor(entry)
    assert calls.native_value == 1
    assert calls.extra_state_attributes["by_decision"] == {"allow": 1}


# ---- §14.3 own-entity protection --------------------------------------------------------


def test_protect_own_entity_labels_ai_never_and_excludes_assistants(monkeypatch: pytest.MonkeyPatch) -> None:
    entity_id = "switch.mcpguard_enabled"
    never = SimpleNamespace(label_id="never_label")
    labels_reg = FakeLabelRegistry(never)
    entities_reg = FakeEntityRegistry(SimpleNamespace(labels={"existing"}))
    patch_registries(monkeypatch, labels_reg, entities_reg)
    expose = Mock()
    monkeypatch.setattr("custom_components.mcpguard.entity.async_expose_entity", expose)
    hass = SimpleNamespace(data={DATA_EXPOSED_ENTITIES: object()})

    protect_own_entity(hass, entity_id)

    assert labels_reg.looked_up == [LABEL_NAMES[LABEL_NEVER]]
    assert entities_reg.updates == [(entity_id, {"existing", "never_label"})]
    assert expose.call_count == len(KNOWN_ASSISTANTS)
    expose.assert_has_calls([call(hass, assistant, entity_id, False) for assistant in KNOWN_ASSISTANTS], any_order=True)


def test_protect_own_entity_is_idempotent_when_label_present(monkeypatch: pytest.MonkeyPatch) -> None:
    entity_id = "switch.mcpguard_enabled"
    labels_reg = FakeLabelRegistry(SimpleNamespace(label_id="never_label"))
    entities_reg = FakeEntityRegistry(SimpleNamespace(labels={"never_label"}))
    patch_registries(monkeypatch, labels_reg, entities_reg)
    expose = Mock()
    monkeypatch.setattr("custom_components.mcpguard.entity.async_expose_entity", expose)

    protect_own_entity(SimpleNamespace(data={DATA_EXPOSED_ENTITIES: object()}), entity_id)

    assert entities_reg.updates == []
    assert expose.call_count == len(KNOWN_ASSISTANTS)


@pytest.mark.parametrize(
    ("never_label", "entry"),
    [
        (None, SimpleNamespace(labels={"existing"})),
        (SimpleNamespace(label_id="never_label"), None),
    ],
)
def test_protect_own_entity_skips_label_update_without_label_or_entry(
    monkeypatch: pytest.MonkeyPatch, never_label: Any, entry: Any
) -> None:
    entity_id = "switch.mcpguard_enabled"
    labels_reg = FakeLabelRegistry(never_label)
    entities_reg = FakeEntityRegistry(entry)
    patch_registries(monkeypatch, labels_reg, entities_reg)
    expose = Mock()
    monkeypatch.setattr("custom_components.mcpguard.entity.async_expose_entity", expose)

    protect_own_entity(SimpleNamespace(data={DATA_EXPOSED_ENTITIES: object()}), entity_id)

    assert entities_reg.updates == []
    # Voice-assistant exclusion happens regardless of the label update.
    assert expose.call_count == len(KNOWN_ASSISTANTS)


def test_protect_own_entity_without_exposed_entities_store_still_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entity_id = "switch.mcpguard_enabled"
    labels_reg = FakeLabelRegistry(SimpleNamespace(label_id="never_label"))
    entities_reg = FakeEntityRegistry(SimpleNamespace(labels={"existing"}))
    patch_registries(monkeypatch, labels_reg, entities_reg)
    expose = Mock()
    monkeypatch.setattr("custom_components.mcpguard.entity.async_expose_entity", expose)

    protect_own_entity(SimpleNamespace(data={}), entity_id)

    assert entities_reg.updates == [(entity_id, {"existing", "never_label"})]
    expose.assert_not_called()


def test_protect_own_entity_does_not_change_entity_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    switch = EnabledSwitch(make_entry("cfg1"))
    entity_id, unique_id = switch.entity_id, switch.unique_id
    labels_reg = FakeLabelRegistry(SimpleNamespace(label_id="never_label"))
    entities_reg = FakeEntityRegistry(SimpleNamespace(labels=set()))
    patch_registries(monkeypatch, labels_reg, entities_reg)
    expose = Mock()
    monkeypatch.setattr("custom_components.mcpguard.entity.async_expose_entity", expose)

    protect_own_entity(SimpleNamespace(data={}), entity_id)

    assert switch.entity_id == entity_id == "switch.mcpguard_enabled"
    assert switch.unique_id == unique_id == "cfg1_enabled"
    assert switch.is_on is True
    expose.assert_not_called()
