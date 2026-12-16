"""Per-entity facts from the registries (plan §10.2, §11.3)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)

from custom_components.mcpguard.const import DOMAIN
from custom_components.mcpguard.facts import FactsBuilder
from custom_components.mcpguard.policy.engine import EntityFacts


class FakeEntityRegistry:
    def __init__(self, entries: dict[str, Any] | None = None) -> None:
        self.entries = entries or {}

    def async_get(self, entity_id: str) -> Any:
        return self.entries.get(entity_id)


class FakeDeviceRegistry:
    def __init__(self, devices: dict[str, Any] | None = None) -> None:
        self.devices = devices or {}

    def async_get(self, device_id: str) -> Any:
        return self.devices.get(device_id)


class FakeAreaRegistry:
    def __init__(self, areas: dict[str, Any] | None = None) -> None:
        self.areas = areas or {}

    def async_get_area(self, area_id: str) -> Any:
        return self.areas.get(area_id)


class FakeFloorRegistry:
    def __init__(self, floors: dict[str, Any] | None = None) -> None:
        self.floors = floors or {}

    def async_get_floor(self, floor_id: str) -> Any:
        return self.floors.get(floor_id)


class FakeLabelRegistry:
    def __init__(self, labels: dict[str, Any] | None = None) -> None:
        self.labels = labels or {}

    def async_get_label(self, label_id: str) -> Any:
        return self.labels.get(label_id)


class FakeStateMachine:
    def __init__(self, states: dict[str, Any]) -> None:
        self._states = states

    def get(self, entity_id: str) -> Any:
        return self._states.get(entity_id)


class FakeHass:
    def __init__(self, states: dict[str, Any] | None = None) -> None:
        self.states = FakeStateMachine(states or {})


@pytest.fixture
def registries(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Fake registry accessors wired into the module paths FactsBuilder reads."""
    ents = FakeEntityRegistry()
    devs = FakeDeviceRegistry()
    areas = FakeAreaRegistry()
    floors = FakeFloorRegistry()
    labels = FakeLabelRegistry()
    monkeypatch.setattr("homeassistant.helpers.entity_registry.async_get", lambda _hass: ents)
    monkeypatch.setattr("homeassistant.helpers.device_registry.async_get", lambda _hass: devs)
    monkeypatch.setattr("homeassistant.helpers.area_registry.async_get", lambda _hass: areas)
    monkeypatch.setattr("homeassistant.helpers.floor_registry.async_get", lambda _hass: floors)
    monkeypatch.setattr("homeassistant.helpers.label_registry.async_get", lambda _hass: labels)
    return SimpleNamespace(ents=ents, devs=devs, areas=areas, floors=floors, labels=labels)


def entity(**overrides: Any) -> Any:
    defaults: dict[str, Any] = dict(
        labels=set(),
        platform="light",
        device_id=None,
        area_id=None,
        device_class=None,
        original_device_class=None,
        disabled_by=None,
        hidden_by=None,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def state(attributes: dict[str, Any] | None = None) -> Any:
    return SimpleNamespace(attributes=attributes or {})


def facts_for(states: dict[str, Any], entity_id: str) -> EntityFacts:
    return FactsBuilder(FakeHass(states)).facts(entity_id)


# ---- labels, area, floor, platform (§10.2, §11.3) --------------------------------------


def test_facts_merge_entity_device_parent_and_area_labels(registries: SimpleNamespace) -> None:
    # The parent is a real DeviceEntry, so the `via_device_id` branch is taken; its own
    # parent is missing, which must simply end the chain.
    parent = dr.DeviceEntry(config_entry_id="cfg", labels={"ai_control", "shared"}, via_device_id="ghost_ancestor")
    child = SimpleNamespace(
        labels={"ai_read", "shared"}, parent_device_id="dev_parent", area_id="area_1", disabled_by=None
    )
    registries.devs.devices.update(dev_parent=parent, dev_child=child)
    registries.areas.areas["area_1"] = SimpleNamespace(labels={"ai_ask"}, floor_id="floor_1")
    registries.floors.floors["floor_1"] = SimpleNamespace(floor_id="floor_1")
    for label_id in ("ai_read", "ai_control", "ai_ask", "shared"):
        registries.labels.labels[label_id] = SimpleNamespace(label_id=label_id)
    registries.ents.entries["light.lab"] = entity(labels={"ai_read", "shared"}, device_id="dev_child")

    facts = facts_for({"light.lab": state()}, "light.lab")

    assert facts.labels == frozenset({"ai_read", "ai_control", "ai_ask", "shared"})
    assert facts.area_id == "area_1"
    assert facts.floor_id == "floor_1"
    assert facts.platform == "light"
    assert not facts.own
    assert facts.device_class is None


def test_facts_own_entities_and_plain_entities(registries: SimpleNamespace) -> None:
    registries.ents.entries["switch.mcpguard_enabled"] = entity(platform=DOMAIN)
    own = facts_for({"switch.mcpguard_enabled": state()}, "switch.mcpguard_enabled")
    assert own.own is True
    assert own.platform == DOMAIN
    assert own.labels == frozenset()

    registries.ents.entries["climate.plain"] = entity(platform="climate")
    plain = facts_for({"climate.plain": state()}, "climate.plain")
    assert not plain.own
    assert plain.platform == "climate"
    assert plain.area_id is None
    assert plain.floor_id is None
    assert plain.device_class is None


def test_facts_without_registry_entry_reads_state_device_class(registries: SimpleNamespace) -> None:
    facts = facts_for({"light.unregistered": state({"device_class": "garage"})}, "light.unregistered")
    assert facts.labels == frozenset()
    assert facts.platform is None
    assert not facts.own
    assert facts.area_id is None
    assert facts.device_class == "garage"


def test_facts_unknown_device_is_ignored(registries: SimpleNamespace) -> None:
    registries.labels.labels["ai_read"] = SimpleNamespace(label_id="ai_read")
    registries.ents.entries["light.lamp"] = entity(labels={"ai_read"}, device_id="dev_missing")
    facts = facts_for({"light.lamp": state()}, "light.lamp")
    assert facts.labels == frozenset({"ai_read"})
    assert facts.area_id is None
    assert facts.floor_id is None


def test_facts_drop_stale_label_ids_everywhere(registries: SimpleNamespace) -> None:
    registries.labels.labels["ai_read"] = SimpleNamespace(label_id="ai_read")
    registries.areas.areas["area_1"] = SimpleNamespace(labels={"ai_ask", "ghost_area"}, floor_id=None)
    registries.devs.devices["dev_1"] = SimpleNamespace(
        labels={"ghost_dev"}, parent_device_id=None, area_id=None, disabled_by=None
    )
    registries.ents.entries["light.stale"] = entity(
        labels={"ai_read", "ghost_entity"}, device_id="dev_1", area_id="area_1"
    )
    facts = facts_for({"light.stale": state()}, "light.stale")
    assert facts.labels == frozenset({"ai_read"})


def test_facts_device_label_chain_stops_on_cycles(registries: SimpleNamespace) -> None:
    registries.labels.labels["ai_read"] = SimpleNamespace(label_id="ai_read")
    registries.devs.devices["dev_a"] = SimpleNamespace(
        labels={"ai_read"}, parent_device_id="dev_b", area_id=None, disabled_by=None
    )
    registries.devs.devices["dev_b"] = SimpleNamespace(
        labels=set(), parent_device_id="dev_a", area_id=None, disabled_by=None
    )
    registries.ents.entries["light.cycle"] = entity(device_id="dev_a")
    facts = facts_for({"light.cycle": state()}, "light.cycle")
    assert facts.labels == frozenset({"ai_read"})


# ---- device class (§12.2) ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("device_class", "original", "attr", "expected"),
    [
        ("brightness", None, "garage", "garage"),  # a denied cover class anywhere wins
        (None, "gate", None, "gate"),
        ("brightness", None, None, "brightness"),  # otherwise the first declared class
        (None, None, None, None),
    ],
)
def test_facts_device_class_selection(
    registries: SimpleNamespace, device_class: str | None, original: str | None, attr: str | None, expected: str | None
) -> None:
    registries.ents.entries["cover.door"] = entity(device_class=device_class, original_device_class=original)
    attributes = {"device_class": attr} if attr else {}
    facts = facts_for({"cover.door": state(attributes)}, "cover.door")
    assert facts.device_class == expected


# ---- area and floor resolution ----------------------------------------------------------


def test_facts_entity_area_wins_over_device_area(registries: SimpleNamespace) -> None:
    registries.areas.areas["area_entity"] = SimpleNamespace(labels=set(), floor_id=None)
    registries.areas.areas["area_device"] = SimpleNamespace(labels=set(), floor_id=None)
    registries.devs.devices["dev_1"] = SimpleNamespace(
        labels=set(), parent_device_id=None, area_id="area_device", disabled_by=None
    )
    registries.ents.entries["light.c"] = entity(device_id="dev_1", area_id="area_entity")
    facts = facts_for({"light.c": state()}, "light.c")
    assert facts.area_id == "area_entity"


def test_facts_floor_requires_registered_floor(registries: SimpleNamespace) -> None:
    registries.areas.areas["area_1"] = SimpleNamespace(labels=set(), floor_id="floor_ghost")
    registries.ents.entries["light.a"] = entity(area_id="area_1")
    facts = facts_for({"light.a": state()}, "light.a")
    assert facts.area_id == "area_1"
    assert facts.floor_id is None


def test_facts_unregistered_area_is_not_reported(registries: SimpleNamespace) -> None:
    registries.devs.devices["dev_1"] = SimpleNamespace(
        labels=set(), parent_device_id=None, area_id="area_missing", disabled_by=None
    )
    registries.ents.entries["light.b"] = entity(device_id="dev_1")
    facts = facts_for({"light.b": state()}, "light.b")
    assert facts.area_id is None


# ---- usable (§11.3 step 3) ---------------------------------------------------------------


def test_usable_requires_visible_enabled_entity_and_state(registries: SimpleNamespace) -> None:
    registries.devs.devices["dev_disabled"] = SimpleNamespace(
        labels=set(), parent_device_id=None, area_id=None, disabled_by=dr.DeviceEntryDisabler.USER
    )
    entries = {
        "light.plain": entity(),
        "light.hidden": entity(hidden_by=er.RegistryEntryHider.USER),
        "light.disabled": entity(disabled_by=er.RegistryEntryDisabler.USER),
        "light.device_disabled": entity(device_id="dev_disabled"),
        "light.no_state": entity(),
    }
    registries.ents.entries.update(entries)
    states = {entity_id: state() for entity_id in entries if entity_id != "light.no_state"}
    states["light.no_entry"] = state()  # a state without a registry entry
    builder = FactsBuilder(FakeHass(states))

    assert builder.usable("light.plain")
    assert not builder.usable("light.hidden")
    assert not builder.usable("light.disabled")
    assert not builder.usable("light.device_disabled")
    assert not builder.usable("light.no_state")
    assert builder.usable("light.no_entry")
    assert not builder.usable("light.ghost")


# ---- entity id handling -----------------------------------------------------------------


def test_facts_pass_entity_id_through_verbatim(registries: SimpleNamespace) -> None:
    entity_id = "light.äther"
    registries.ents.entries[entity_id] = entity(platform="light")
    facts = facts_for({entity_id: state()}, entity_id)
    assert facts.entity_id == entity_id
    assert facts.platform == "light"
