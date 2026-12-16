"""Build policy `EntityFacts` from Home Assistant's registries."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)

from .const import DENIED_COVER_CLASSES, DOMAIN
from .policy.engine import EntityFacts


class FactsBuilder:
    """Snapshot of the registries for one request. Cheap: registries are in memory."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.ents = er.async_get(hass)
        self.devs = dr.async_get(hass)
        self.areas = ar.async_get(hass)
        self.floors = fr.async_get(hass)
        self.labels = lr.async_get(hass)

    def usable(self, entity_id: str) -> bool:
        """§11.3 step 3: drop disabled or hidden registry entities; require a state."""
        entry = self.ents.async_get(entity_id)
        if entry is not None:
            if entry.disabled_by is not None or entry.hidden_by is not None:
                return False
            if entry.device_id and (dev := self.devs.async_get(entry.device_id)) and dev.disabled_by is not None:
                return False
        return self.hass.states.get(entity_id) is not None

    def _device_label_ids(self, device_id: str) -> set[str]:
        """Labels of a device and its parent devices (HA label targeting includes child devices)."""
        labels: set[str] = set()
        seen: set[str] = set()
        current: str | None = device_id
        while current and current not in seen:
            seen.add(current)
            dev = self.devs.async_get(current)
            if dev is None:
                break
            labels |= dev.labels
            current = dev.via_device_id if isinstance(dev, dr.DeviceEntry) else dev.parent_device_id
        return labels

    def facts(self, entity_id: str) -> EntityFacts:
        entry = self.ents.async_get(entity_id)
        platform = entry.platform if entry is not None else None
        device_id = entry.device_id if entry is not None else None
        labels: set[str] = set(entry.labels) if entry is not None else set()
        if device_id:
            labels |= self._device_label_ids(device_id)
        area_id: str | None = entry.area_id if entry is not None else None
        if not area_id and device_id and (dev := self.devs.async_get(device_id)):
            area_id = dev.area_id
        area = self.areas.async_get_area(area_id) if area_id else None
        if area is None:
            area_id = None
        floor_id = None
        if area is not None:
            labels |= area.labels
            if area.floor_id and self.floors.async_get_floor(area.floor_id) is not None:
                floor_id = area.floor_id
        # Stale label IDs left on entities/devices/areas never grant access.
        labels = {label_id for label_id in labels if self.labels.async_get_label(label_id) is not None}

        state = self.hass.states.get(entity_id)
        state_class = state.attributes.get("device_class") if state is not None else None
        values = (*((entry.device_class, entry.original_device_class) if entry is not None else ()), state_class)
        device_classes = [value for value in values if isinstance(value, str)]
        device_class = next(
            (dc for dc in device_classes if dc in DENIED_COVER_CLASSES),
            device_classes[0] if device_classes else None,
        )

        return EntityFacts(
            entity_id=entity_id,
            labels=frozenset(labels),
            area_id=area_id,
            floor_id=floor_id,
            device_class=device_class,
            own=platform == DOMAIN,
            platform=platform,
        )
