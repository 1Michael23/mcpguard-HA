"""Shared device info for MCP Guard's own entities (plan §14.3)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN, NAME, VERSION


def service_device_info(entry: ConfigEntry) -> DeviceInfo:
    """One service device, so entity names read "MCP Guard Enabled" rather than "Enabled"."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=NAME,
        entry_type=DeviceEntryType.SERVICE,
        sw_version=VERSION,
    )
