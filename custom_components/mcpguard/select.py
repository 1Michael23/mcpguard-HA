"""Access mode: `select.mcpguard_mode` (plan §10.8, §14.3).

An ordinary HA select, so scenes, automations, schedules, dashboards and the panel all set it.
Loosening to Open needs an admin (or an automation, which acts without a user); moving to a
stricter mode is always allowed. MCP Guard's own entities are never reachable by its agents.
"""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import access
from .const import DOMAIN, MODE_OPEN, MODES
from .entity import protect_own_entity, service_device_info
from .runtime import Runtime


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[Runtime], async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ModeSelect(entry)])


class ModeSelect(SelectEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "mode"
    _attr_icon = "mdi:shield-lock-outline"
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry[Runtime]) -> None:
        self._rt = entry.runtime_data
        self._attr_options = list(MODES)
        self._attr_unique_id = f"{entry.entry_id}_mode"
        self._attr_device_info = service_device_info(entry)
        self.entity_id = f"select.{DOMAIN}_mode"  # fixed ID, like the kill switch

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in MODES:
            self._rt.mode = last.state  # restored, not changed: no audit record
        self._rt.mode_listeners.append(self.async_write_ha_state)
        self.async_on_remove(lambda: self._rt.mode_listeners.remove(self.async_write_ha_state))
        protect_own_entity(self.hass, self.entity_id)

    @property
    def current_option(self) -> str:
        return self._rt.mode

    async def async_select_option(self, option: str) -> None:
        user_id = self._context.user_id if self._context else None
        if option == MODE_OPEN and option != self._rt.mode and user_id is not None:
            user = await self.hass.auth.async_get_user(user_id)
            if user is None or not user.is_admin:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="mode_open_admin")
        access.set_mode(self._rt, option, source="entity", user_id=user_id)
        self.async_write_ha_state()
