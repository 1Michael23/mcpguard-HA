"""Build policy `EntityFacts` from Home Assistant's registries."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .const import DOMAIN
from .policy.engine import EntityFacts


class FactsBuilder:
    """Snapshot of the registries for one request. Cheap: registries are in memory."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.ents = er.async_get(hass)
        self.devs = dr.async_get(hass)
        self.areas = ar.async_get(hass)

    def usable(self, entity_id: str) -> bool:
        """§11.3 step 3: drop disabled or hidden registry entities; require a state."""
        entry = self.ents.async_get(entity_id)
        if entry is not None and (entry.disabled_by is not None or entry.hidden_by is not None):
            return False
        return self.hass.states.get(entity_id) is not None

    def area_id(self, entity_id: str) -> str | None:
        entry = self.ents.async_get(entity_id)
        if entry is None:
            return None
        if entry.area_id:
            return entry.area_id
        if entry.device_id and (dev := self.devs.async_get(entry.device_id)):
            return dev.area_id
        return None

    def facts(self, entity_id: str) -> EntityFacts:
        entry = self.ents.async_get(entity_id)
        labels: set[str] = set()
        own = False
        device_class: str | None = None
        if entry is not None:
            labels |= entry.labels
            own = entry.platform == DOMAIN
            device_class = entry.device_class or entry.original_device_class
            if entry.device_id and (dev := self.devs.async_get(entry.device_id)):
                labels |= dev.labels
        area_id = self.area_id(entity_id)
        floor_id = None
        if area_id and (area := self.areas.async_get_area(area_id)):
            labels |= area.labels
            floor_id = area.floor_id
        if device_class is None and (state := self.hass.states.get(entity_id)):
            dc = state.attributes.get("device_class")
            device_class = dc if isinstance(dc, str) else None
        return EntityFacts(
            entity_id=entity_id,
            labels=frozenset(labels),
            area_id=area_id,
            floor_id=floor_id,
            device_class=device_class,
            own=own,
        )
