"""Target normalisation (plan §11.2).

Expansion of area, device, label and floor targets, freezing and re-resolution
(§11.3–11.6) arrive with the `control` tool in M3.
"""

from __future__ import annotations

from collections.abc import Iterable
import re

ENTITY_ID = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
_TEMPLATE = ("{{", "{%", "{#")
_MATCH_ALL = frozenset({"all", "none"})


class TargetError(ValueError):
    """The target is malformed (rejected before policy, never partially used)."""


def reject_templates(value: str) -> str:
    """Validator for free-text arguments: no template syntax anywhere (B9). Nothing is rendered."""
    if any(t in value for t in _TEMPLATE):
        raise TargetError("templates are not allowed")
    return value


def normalise_entity_ids(values: Iterable[str]) -> list[str]:
    """Return normalised IDs. Raises `TargetError` for templates, all/none or duplicates.

    IDs that are well-formed but unknown are kept; the caller counts them as
    `not_visible` without saying which (§9.3).
    """
    out: list[str] = []
    seen: set[str] = set()
    for raw in values:
        if not isinstance(raw, str):
            raise TargetError("entity IDs must be strings")
        if any(t in raw for t in _TEMPLATE):
            raise TargetError("templates are not allowed")
        if not raw.isascii():
            # Before lower(): some look-alikes lower-case to ASCII (KELVIN SIGN -> "k").
            raise TargetError("entity IDs must be ASCII")
        for part in raw.split(","):
            eid = part.strip().lower()
            if not eid:
                raise TargetError("malformed entity ID")
            if eid in _MATCH_ALL:
                raise TargetError("'all' and 'none' are not allowed")
            if len(eid) > 255:
                raise TargetError("entity ID must be at most 255 characters")
            if not ENTITY_ID.match(eid):
                raise TargetError("malformed entity ID")
            if eid in seen:
                raise TargetError("duplicate entity ID")
            seen.add(eid)
            out.append(eid)
    return out
