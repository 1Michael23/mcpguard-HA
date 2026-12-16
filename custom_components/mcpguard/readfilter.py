"""Read filtering: attribute allowlists and untrusted-text sanitisation (plan §12)."""

from __future__ import annotations

import re
from typing import Any
import unicodedata


def _attrs(names: str) -> frozenset[str]:
    return frozenset(names.split())


ATTRIBUTES: dict[str, frozenset[str]] = {
    domain: _attrs(names)
    for domain, names in {
        "light": "brightness color_temp_kelvin min_color_temp_kelvin "
        "max_color_temp_kelvin supported_color_modes color_mode",
        "switch": "",
        "fan": "percentage preset_mode",
        "climate": "current_temperature temperature target_temp_high target_temp_low "
        "hvac_mode hvac_modes hvac_action fan_mode fan_modes min_temp max_temp",
        "humidifier": "humidity current_humidity min_humidity max_humidity mode",
        "sensor": "unit_of_measurement device_class state_class",
        "binary_sensor": "device_class",
    }.items()
}

ALWAYS_DROPPED = _attrs(
    "entity_picture access_token latitude longitude gps_accuracy ip ip_address mac host "
    "serial_number token password api_key"
)

MAX_NAME = 64


def sanitize_text(value: Any, limit: int = MAX_NAME) -> str:
    """§12.3: strip control, zero-width and bidi characters and newlines; truncate."""
    text = str(value) if value is not None else ""
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in "\r\n\t" or cat in ("Zl", "Zp"):
            out.append(" ")
        # Drop control, format (incl. zero-width/bidi), private use and surrogate characters.
        elif cat not in ("Cc", "Cf", "Co", "Cs"):
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()[:limit]


def _clean_value(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [_clean_value(v) for v in value[:50]]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return sanitize_text(value, 128)


def filter_attributes(domain: str, attributes: dict[str, Any]) -> dict[str, Any]:
    allowed = ATTRIBUTES.get(domain, frozenset()) - ALWAYS_DROPPED
    return {k: _clean_value(v) for k, v in attributes.items() if k in allowed}


def state_value(state: str) -> str:
    return sanitize_text(state, 255)
