"""Read filtering: attribute allowlists and untrusted-text sanitisation (plan §12)."""

from __future__ import annotations

import re
from typing import Any
import unicodedata

ATTRIBUTES: dict[str, frozenset[str]] = {
    "light": frozenset(
        {
            "brightness",
            "color_temp_kelvin",
            "min_color_temp_kelvin",
            "max_color_temp_kelvin",
            "supported_color_modes",
            "color_mode",
        }
    ),
    "switch": frozenset(),
    "fan": frozenset({"percentage", "preset_mode"}),
    "climate": frozenset(
        {
            "current_temperature",
            "temperature",
            "target_temp_high",
            "target_temp_low",
            "hvac_mode",
            "hvac_modes",
            "hvac_action",
            "fan_mode",
            "fan_modes",
            "min_temp",
            "max_temp",
        }
    ),
    "humidifier": frozenset({"humidity", "current_humidity", "min_humidity", "max_humidity", "mode"}),
    "sensor": frozenset({"unit_of_measurement", "device_class", "state_class"}),
    "binary_sensor": frozenset({"device_class"}),
}

ALWAYS_DROPPED = frozenset(
    {
        "entity_picture",
        "access_token",
        "latitude",
        "longitude",
        "gps_accuracy",
        "ip",
        "ip_address",
        "mac",
        "host",
        "serial_number",
        "token",
        "password",
        "api_key",
    }
)

MAX_NAME = 64
_BIDI = re.compile("[\u202a-\u202e\u2066-\u2069\u200e\u200f\u061c]")


def sanitize_text(value: Any, limit: int = MAX_NAME) -> str:
    """§12.3: strip control, zero-width and bidi characters and newlines; truncate."""
    text = str(value) if value is not None else ""
    text = _BIDI.sub("", text)
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in "\r\n\t":
            out.append(" ")
        elif cat in ("Cc", "Cf", "Co", "Cs", "Zl", "Zp"):
            continue  # control, format (incl. zero-width), private use, surrogates, separators
        else:
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()[:limit]


def _clean_value(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_text(value, 128)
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
