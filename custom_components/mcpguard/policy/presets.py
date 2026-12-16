"""Labels and presets (plan §10.2, §10.7)."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, label_registry as lr

from ..const import (
    ALWAYS_DENIED_DOMAINS,
    DENIED_COVER_CLASSES,
    DOMAIN,
    LABEL_ANYTIME,
    LABEL_ASK,
    LABEL_CONTROL,
    LABEL_NAMES,
    LABEL_NEVER,
    LABEL_READ,
)

_LOGGER = logging.getLogger(__name__)

PRESET_LOOK = "look_only"
PRESET_LIGHTS_CLIMATE = "lights_climate"
PRESET_CUSTOM = "custom"
PRESETS = (PRESET_LOOK, PRESET_LIGHTS_CLIMATE, PRESET_CUSTOM)

LOOK_DOMAINS = frozenset({"light", "switch", "fan", "climate", "humidifier"})
LOOK_SENSOR_CLASSES = frozenset(
    {
        "temperature",
        "humidity",
        "power",
        "energy",
        "illuminance",
        "carbon_dioxide",
        "pm25",
        "door",
        "window",
        "motion",
        "moisture",
    }
)
CONTROL_DOMAINS = frozenset({"light", "fan", "climate"})
# Only smart plugs get the ask tier. Integrations expose dozens of other switches (firewall rules,
# camera detection, router Wi-Fi, printer settings) that a preset must not hand to agents (STATUS L1).
ASK_SWITCH_CLASSES = frozenset({"outlet"})


LABEL_ICONS = {LABEL_NEVER: "mdi:shield-off-outline", LABEL_ANYTIME: "mdi:clock-check-outline"}


def ensure_label(hass: HomeAssistant, role: str) -> str:
    """The label for one role, created if missing. Returns its label_id."""
    reg = lr.async_get(hass)
    name = LABEL_NAMES[role]
    label = reg.async_get_label_by_name(name) or reg.async_create(name, icon=LABEL_ICONS.get(role, "mdi:robot"))
    return label.label_id


async def ensure_labels(hass: HomeAssistant) -> dict[str, str]:
    """Create MCP Guard's labels if missing. Returns role → label_id. Presets never assign AI anytime."""
    return {role: ensure_label(hass, role) for role in LABEL_NAMES}


def _assignable(entry: er.RegistryEntry) -> bool:
    """Whether a preset may label this registry entity.

    Config and diagnostic entities are device settings, not appliances: presets never touch them.
    """
    if entry.disabled_by is not None or entry.hidden_by is not None or entry.platform == DOMAIN:
        return False
    if entry.entity_category is not None:
        return False
    if entry.domain in ALWAYS_DENIED_DOMAINS:
        return False
    dc = entry.device_class or entry.original_device_class
    return not (entry.domain == "cover" and dc in DENIED_COVER_CLASSES)


def preset_assignments(hass: HomeAssistant, preset: str) -> dict[str, str]:
    """entity_id → label role the preset would apply. Only registry entities can carry labels."""
    if preset == PRESET_CUSTOM:
        return {}
    out: dict[str, str] = {}
    for entry in er.async_get(hass).entities.values():
        if not _assignable(entry):
            continue
        domain = entry.domain
        dc = entry.device_class or entry.original_device_class
        look = domain in LOOK_DOMAINS or (domain in ("sensor", "binary_sensor") and dc in LOOK_SENSOR_CLASSES)
        if not look:
            continue
        role = LABEL_READ
        if preset == PRESET_LIGHTS_CLIMATE:
            if domain in CONTROL_DOMAINS:
                role = LABEL_CONTROL
            elif domain == "switch" and dc in ASK_SWITCH_CLASSES:
                role = LABEL_ASK
        out[entry.entity_id] = role
    return out


def apply_assignments(hass: HomeAssistant, labels: dict[str, str], assignments: dict[str, str]) -> int:
    """Add the preset label to each entity. Existing labels are kept. Returns the count."""
    reg = er.async_get(hass)
    label_reg = lr.async_get(hass)
    count = 0
    for entity_id, role in assignments.items():
        entry = reg.async_get(entity_id)
        if entry is None or not _assignable(entry):
            continue
        label_id = labels.get(role)
        if not label_id or label_reg.async_get_label(label_id) is None:
            _LOGGER.warning("Skipping preset label for %s: label role %s is missing", entity_id, role)
            continue
        if label_id not in entry.labels:
            reg.async_update_entity(entity_id, labels={*entry.labels, label_id})
        count += 1
    return count
