"""MCP Guard sensors (plan §14.3)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, label_registry as lr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .audit import AuditRecord
from .const import DOMAIN, LABEL_NAMES, LABEL_NEVER
from .entity import service_device_info
from .runtime import Runtime

DECISION_ATTRIBUTES = ("proposal_id", "client", "decision", "time")


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry[Runtime], async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PendingSensor(entry), LastDecisionSensor(entry), CallsTodaySensor(entry)])


def _decision_of(rec: AuditRecord) -> str | None:
    if rec.decision:
        return str(rec.decision)
    if rec.event == "tool_call" and rec.outcome == "ok":
        return "allow"
    return None


def _decision_bucket(rec: AuditRecord) -> str:
    return _decision_of(rec) or rec.outcome or "unknown"


def _pending_count(rt: Runtime) -> int:
    requests = sum(1 for request in rt.requests.values() if request.status == "pending")
    proposals = sum(1 for prompt in rt.broker.prompts.values() if prompt.open and prompt.kind == "proposal")
    return requests + proposals


def _parse_ts(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _calls_today(rt: Runtime) -> tuple[int, dict[str, Any]]:
    start = dt_util.start_of_local_day()
    counts: dict[str, int] = {}
    total = 0
    for rec in rt.audit.records:
        if rec.event != "tool_call":
            continue
        when = _parse_ts(rec.ts)
        if when is None or when < start:
            continue
        decision = _decision_bucket(rec)
        counts[decision] = counts.get(decision, 0) + 1
        total += 1
    return total, {"by_decision": counts}


class _McpGuardSensor(SensorEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry[Runtime], key: str) -> None:
        self._rt = entry.runtime_data
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = service_device_info(entry)
        # Fixed ID (§14.3): a preset entity_id is not prefixed with the device name.
        self.entity_id = f"sensor.{DOMAIN}_{key}"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._apply_never_label()

    def _apply_never_label(self) -> None:
        label = lr.async_get(self.hass).async_get_label_by_name(LABEL_NAMES[LABEL_NEVER])
        registry = er.async_get(self.hass)
        if label is None or (registry_entry := registry.async_get(self.entity_id)) is None:
            return
        if label.label_id not in registry_entry.labels:
            registry.async_update_entity(self.entity_id, labels={*registry_entry.labels, label.label_id})


class PendingSensor(_McpGuardSensor):
    _attr_icon = "mdi:shield-alert"

    def __init__(self, entry: ConfigEntry[Runtime]) -> None:
        super().__init__(entry, "pending")
        self._attr_native_value = _pending_count(self._rt)

    @callback
    def _refresh(self) -> None:
        self._attr_native_value = _pending_count(self._rt)
        self.async_write_ha_state()

    @callback
    def _on_broker_change(self, _prompt: Any) -> None:
        self._refresh()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._rt.broker.subscribe(self._on_broker_change))
        self._attr_native_value = _pending_count(self._rt)


class LastDecisionSensor(_McpGuardSensor):
    _attr_icon = "mdi:shield-check"

    def __init__(self, entry: ConfigEntry[Runtime]) -> None:
        super().__init__(entry, "last_decision")
        self._attr_native_value = None
        self._attr_extra_state_attributes = {}
        for rec in reversed(self._rt.audit.records):
            if self._set_from_record(rec):
                break

    def _set_from_record(self, rec: AuditRecord) -> bool:
        decision = _decision_of(rec)
        if decision is None:
            return False
        self._attr_native_value = decision
        self._attr_extra_state_attributes = {
            "proposal_id": rec.proposal_id,
            "client": rec.client,
            "decision": decision,
            "time": rec.ts,
        }
        return True

    @callback
    def _on_audit(self, rec: AuditRecord) -> None:
        if self._set_from_record(rec):
            self.async_write_ha_state()

    @callback
    def _on_bus_decision(self, event: Event) -> None:
        data = event.data
        decision = data.get("decision")
        if not decision:
            return
        self._attr_native_value = str(decision)
        self._attr_extra_state_attributes = {
            "proposal_id": data.get("proposal_id") or data.get("id"),
            "client": data.get("client"),
            "decision": str(decision),
            "time": dt_util.utcnow().isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        }
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._rt.audit.subscribe(self._on_audit))
        self.async_on_remove(self.hass.bus.async_listen(f"{DOMAIN}_decision", self._on_bus_decision))
        if self._attr_native_value is None:
            last = await self.async_get_last_state()
            if last is not None and last.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                self._attr_native_value = last.state
                attributes = {key: last.attributes[key] for key in DECISION_ATTRIBUTES if key in last.attributes}
                attributes.setdefault("decision", last.state)
                self._attr_extra_state_attributes = attributes


class CallsTodaySensor(_McpGuardSensor):
    _attr_icon = "mdi:counter"

    def __init__(self, entry: ConfigEntry[Runtime]) -> None:
        super().__init__(entry, "calls_today")
        self._restore_total = 0
        self._restore_by_decision: dict[str, int] = {}
        self._attr_native_value, self._attr_extra_state_attributes = self._computed()

    def _computed(self) -> tuple[int, dict[str, Any]]:
        total, attrs = _calls_today(self._rt)
        counts = dict(attrs["by_decision"])
        for decision, value in self._restore_by_decision.items():
            counts[decision] = counts.get(decision, 0) + value
        return total + self._restore_total, {"by_decision": counts}

    @callback
    def _refresh(self) -> None:
        self._attr_native_value, self._attr_extra_state_attributes = self._computed()
        self.async_write_ha_state()

    @callback
    def _on_audit(self, rec: AuditRecord) -> None:
        if rec.event == "tool_call":
            self._refresh()

    @callback
    def _on_midnight(self, _now: datetime) -> None:
        self._restore_total = 0
        self._restore_by_decision = {}
        self._refresh()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._rt.audit.subscribe(self._on_audit))
        self.async_on_remove(async_track_time_change(self.hass, self._on_midnight, hour=0, minute=0, second=0))
        if self._attr_native_value == 0:
            last = await self.async_get_last_state()
            if (
                last is not None
                and last.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)
                and dt_util.as_local(last.last_reported).date() == dt_util.now().date()
            ):
                try:
                    restored = int(float(last.state))
                except (TypeError, ValueError):
                    restored = None
                if restored is not None and restored >= 0:
                    self._restore_total = restored
                    attrs = last.attributes.get("by_decision")
                    if isinstance(attrs, dict):
                        self._restore_by_decision = {
                            str(key): int(value)
                            for key, value in attrs.items()
                            if isinstance(value, (int, float)) and not isinstance(value, bool)
                        }
                    self._attr_native_value, self._attr_extra_state_attributes = self._computed()
