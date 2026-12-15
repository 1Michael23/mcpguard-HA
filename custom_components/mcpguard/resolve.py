"""Target normalisation, expansion and freezing (plan §11.2–11.5).

Re-resolution at commit (§11.6) arrives with proposals in M4: it calls `resolve_target`
again and compares `fingerprint`s.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids

from .facts import FactsBuilder

ENTITY_ID = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
REGISTRY_ID = re.compile(r"^[a-z0-9_]{1,64}$")  # area, floor and label IDs are slugs; device IDs are hex
TARGET_KEYS = ("entity_id", "area_id", "device_id", "label_id", "floor_id")
# §11.3: helper groups (light/switch/fan groups, old-style group.*) expand at most this deep.
GROUP_DEPTH = 3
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


def normalise_registry_ids(values: Iterable[str]) -> list[str]:
    """Area, device, label and floor IDs: same rules as entity IDs, slug-shaped (§11.2)."""
    out: list[str] = []
    for raw in values:
        if not isinstance(raw, str):
            raise TargetError("IDs must be strings")
        reject_templates(raw)
        if not raw.isascii():
            raise TargetError("IDs must be ASCII")
        rid = raw.strip().lower()
        if rid in _MATCH_ALL:
            raise TargetError("'all' and 'none' are not allowed")
        if not REGISTRY_ID.match(rid):
            raise TargetError("malformed ID")
        if rid in out:
            raise TargetError("duplicate ID")
        out.append(rid)
    return out


@dataclass
class Resolution:
    """An explicit, frozen entity list (§11.1). Only `entities` may ever reach a service call."""

    entities: list[str] = field(default_factory=list)
    # Entity IDs the agent named itself (after group expansion they may be gone from `entities`).
    explicit: set[str] = field(default_factory=set)
    # Groups that were expanded. Never called, but they must pass policy too: `AI never` on a
    # group protects it even if each member is allowed.
    groups: list[str] = field(default_factory=list)
    missing: int = 0  # named entities that do not exist or are disabled/hidden (counted, not named)
    too_deep: bool = False  # a group nested deeper than GROUP_DEPTH: the call must be denied (B8)


def _group_members(hass: HomeAssistant, entity_id: str) -> list[str] | None:
    """Members of a helper group (its `entity_id` attribute), or None if it is not a group."""
    state = hass.states.get(entity_id)
    members = state.attributes.get("entity_id") if state else None
    if not isinstance(members, (list, tuple)):
        return None
    return [m.lower() for m in members if isinstance(m, str) and m != entity_id]


def resolve_target(hass: HomeAssistant, target: dict[str, list[str]], domains: Iterable[str]) -> Resolution:
    """§11.3–11.5: expand a normalised target to entities in `domains`.

    HA's own target helper resolves areas, devices, floors and labels (config and diagnostic
    entities excluded, as HA does). Groups are expanded here, not by HA, because HA's expansion
    has no depth limit. Entities named explicitly keep their domain so policy sees, and denies,
    an explicit lock (B2); entities reached indirectly are filtered to the action's domains.
    """
    allowed = frozenset(domains)
    fb = FactsBuilder(hass)
    res = Resolution(explicit=set(target.get("entity_id", [])))
    selection = TargetSelection({k: v for k, v in target.items() if v})
    selected = async_extract_referenced_entity_ids(hass, selection, expand_group=False)
    found: list[str] = []

    def add(entity_id: str, depth: int, direct: bool, path: frozenset[str]) -> None:
        if entity_id in path:
            return  # cycle
        if not fb.usable(entity_id):
            res.missing += direct
            return
        relevant = direct or entity_id.partition(".")[0] in allowed
        members = _group_members(hass, entity_id)
        if members is not None:
            if depth >= GROUP_DEPTH:
                res.too_deep = True
                return
            if relevant and entity_id not in res.groups:
                res.groups.append(entity_id)
            for member in members:
                add(member, depth + 1, False, path | {entity_id})
            return
        if relevant and entity_id not in found:
            found.append(entity_id)

    for entity_id in sorted(res.explicit):
        if hass.states.get(entity_id) is None:
            res.missing += 1
        else:
            add(entity_id, 0, True, frozenset())
    for entity_id in sorted(selected.indirectly_referenced):
        add(entity_id, 0, False, frozenset())
    res.entities = sorted(found)
    return res


def fingerprint(action: str, value: Any, entities: Iterable[str]) -> str:
    """§11.4: canonical SHA-256 of what would run, bound to an approval in M4."""
    doc = {"action": action, "entities": sorted(entities), "value": value}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
