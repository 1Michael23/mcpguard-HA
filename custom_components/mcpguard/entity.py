"""Shared helpers for MCP Guard's own entities (plan §14.3)."""

from __future__ import annotations

from homeassistant.components.homeassistant.const import DATA_EXPOSED_ENTITIES
from homeassistant.components.homeassistant.exposed_entities import KNOWN_ASSISTANTS, async_expose_entity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, label_registry as lr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN, LABEL_NAMES, LABEL_NEVER, NAME, VERSION


def service_device_info(entry: ConfigEntry) -> DeviceInfo:
    """One service device, so entity names read "MCP Guard Enabled" rather than "Enabled"."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=NAME,
        entry_type=DeviceEntryType.SERVICE,
        sw_version=VERSION,
    )


@callback
def protect_own_entity(hass: HomeAssistant, entity_id: str) -> None:
    """§14.3: label AI never and hide from voice assistants (Assist, Alexa, Google).

    Policy already denies MCP Guard's own entities to its agents by platform. This keeps the
    kill switch and the access mode away from other AI paths too, such as an LLM Assist agent.
    """
    label = lr.async_get(hass).async_get_label_by_name(LABEL_NAMES[LABEL_NEVER])
    registry = er.async_get(hass)
    if label and (entry := registry.async_get(entity_id)) and label.label_id not in entry.labels:
        registry.async_update_entity(entity_id, labels={*entry.labels, label.label_id})
    if DATA_EXPOSED_ENTITIES in hass.data:
        for assistant in KNOWN_ASSISTANTS:
            async_expose_entity(hass, assistant, entity_id, False)
