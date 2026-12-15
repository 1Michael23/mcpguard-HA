"""Kill switch: `switch.mcpguard_enabled` (plan §14.3). Off denies every call."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, label_registry as lr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, LABEL_NAMES, LABEL_NEVER
from .entity import service_device_info
from .runtime import Runtime


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[Runtime], async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([EnabledSwitch(entry)])


class EnabledSwitch(SwitchEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "enabled"
    _attr_icon = "mdi:shield-key"
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry[Runtime]) -> None:
        self._rt = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_enabled"
        self._attr_device_info = service_device_info(entry)
        # Fixed ID (§14.3): a preset entity_id is not prefixed with the device name.
        self.entity_id = f"switch.{DOMAIN}_enabled"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None:
            self._rt.set_enabled(last.state != STATE_OFF)
        self.async_on_remove(self._listen())
        # §14.3: MCP Guard's own entities carry AI never (policy also denies them by platform).
        label = lr.async_get(self.hass).async_get_label_by_name(LABEL_NAMES[LABEL_NEVER])
        reg = er.async_get(self.hass)
        if label and (entry := reg.async_get(self.entity_id)) and label.label_id not in entry.labels:
            reg.async_update_entity(self.entity_id, labels={*entry.labels, label.label_id})

    def _listen(self) -> Any:
        def changed() -> None:
            self.async_write_ha_state()

        self._rt.enabled_listeners.append(changed)
        return lambda: self._rt.enabled_listeners.remove(changed)

    @property
    def is_on(self) -> bool:
        return self._rt.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._rt.set_enabled(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._rt.set_enabled(False)
