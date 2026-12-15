"""Admin WebSocket commands behind the panel's access editor (plan §14.4, §14.5).

The profile builder, the entity explorer and the YAML editor all edit one thing: the policy part of
the entry options (profiles, limits, approvals). Saving validates it as a whole, refuses changes that
would strand a connection, writes an audit record, and applies it by reloading the entry. Every
command requires an HA admin; no MCP token can reach them (P4, I1).
"""

from __future__ import annotations

from copy import deepcopy
import logging
from typing import Any

import probatio as vol
import yaml

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, label_registry as lr

from . import access
from .audit import AuditRecord
from .const import (
    CONF_APPROVALS,
    CONF_LABELS,
    CONF_LIMITS,
    CONF_PROFILES,
    DOMAIN,
    LABEL_ANYTIME,
    LABEL_ASK,
    LABEL_CONTROL,
    LABEL_NEVER,
    LABEL_READ,
)
from .facts import FactsBuilder
from .policy.engine import CONTROL, READ, Policy, Tier, deny_reason, entity_tier
from .policy.schema import TOOLS_ALL, PolicyError, parse_policy
from .readfilter import sanitize_text
from .runtime import Runtime
from .websocket import _rt, integration_name

_LOGGER = logging.getLogger(__name__)

POLICY_KEYS = (CONF_PROFILES, CONF_LIMITS, CONF_APPROVALS)
MAX_YAML = 256 * 1024
MAX_ALIASES = 32  # no policy needs YAML aliases; this caps alias bombs
# Roles the bulk label action may set; `AI protected` is for scripts and automations (I7), not here.
LABEL_ROLES = (LABEL_READ, LABEL_CONTROL, LABEL_ASK, LABEL_NEVER)
MAX_BULK = 2000
YAML_HEADER = (
    "# MCP Guard policy: profiles, limits and approvals (plan §10.3).\n"
    "# Rules select entities by labels, areas, floors, integrations, domains or entity_ids, by ID.\n"
    "# Deny beats ask beats allow. AI never, locks, alarms, cameras and MCP Guard itself are always denied.\n"
)


@callback
def async_register(hass: HomeAssistant) -> None:
    for handler in (ws_policy_get, ws_policy_save, ws_policy_entities, ws_labels_apply):
        websocket_api.async_register_command(hass, handler)


# ---- helpers --------------------------------------------------------------------------------


def stored_policy(rt: Runtime) -> dict[str, Any]:
    return {key: deepcopy(rt.entry.options[key]) for key in POLICY_KEYS if key in rt.entry.options}


def dump_yaml(policy: dict[str, Any]) -> str:
    body = yaml.safe_dump(policy, sort_keys=False, allow_unicode=True, default_flow_style=False, width=100)
    return YAML_HEADER + str(body)


def parse_yaml(text: str) -> dict[str, Any]:
    """Safe YAML only: no tags, so no !include, !secret or !env_var (nothing reads files)."""
    if len(text) > MAX_YAML:
        raise PolicyError("the policy is too large")
    try:
        if sum(1 for event in yaml.parse(text) if isinstance(event, yaml.AliasEvent)) > MAX_ALIASES:
            raise PolicyError(f"the policy uses too many YAML aliases (max {MAX_ALIASES})")
        data = yaml.safe_load(text)
    except yaml.YAMLError as err:
        mark = getattr(err, "problem_mark", None)
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark is not None else ""
        problem = getattr(err, "problem", None) or "invalid YAML"
        raise PolicyError(f"YAML error{where}: {problem}") from err
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise PolicyError("the policy must be a mapping with profiles, limits and approvals")
    _fix_times(data)
    return data


def _fix_times(data: dict[str, Any]) -> None:
    """YAML 1.1 reads an unquoted 22:30 as the number 1350; quiet hours mean HH:MM."""
    quiet = (data.get(CONF_APPROVALS) or {}).get("quiet_hours") if isinstance(data.get(CONF_APPROVALS), dict) else None
    if isinstance(quiet, dict):
        for key in ("start", "end"):
            value = quiet.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 24 * 60:
                quiet[key] = f"{value // 60:02d}:{value % 60:02d}"


def _candidate(rt: Runtime, policy: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(str(k) for k in policy if k not in POLICY_KEYS)
    if unknown:
        raise PolicyError(f"unknown top-level key(s): {', '.join(unknown)}; expected {', '.join(POLICY_KEYS)}")
    options = {k: v for k, v in rt.entry.options.items() if k not in POLICY_KEYS}
    return {**options, **deepcopy(policy)}


def _usage(rt: Runtime) -> dict[str, list[dict[str, str]]]:
    """What depends on each profile, structured: live connections and client mappings."""
    used: dict[str, list[dict[str, str]]] = {}
    for conn in rt.store.connections.values():
        if not conn.revoked:
            kind = "static" if conn.kind == "static" else "connection"
            used.setdefault(conn.profile, []).append({"kind": kind, "name": sanitize_text(conn.client_name, 64)})
    for config in rt.clients().values():
        used.setdefault(config["profile"], []).append({"kind": "client", "name": sanitize_text(config["name"], 64)})
    return used


def _describe(use: dict[str, str]) -> str:
    kinds = {"static": "static token", "connection": "connection", "client": "client"}
    return f"{kinds[use['kind']]} {use['name']}"


def _stranded(rt: Runtime, policy: Policy) -> list[str]:
    errors = []
    for profile, users in sorted(_usage(rt).items()):
        if profile not in policy.profiles:
            errors.append(f"Profile {profile!r} is still used by {', '.join(_describe(u) for u in users)}.")
    for conn in rt.store.connections.values():
        target = policy.profiles.get(conn.profile)
        if not conn.revoked and conn.kind == "static" and target is not None and target.ask_tier:
            errors.append(
                f"Profile {conn.profile!r} is used by static token {sanitize_text(conn.client_name, 64)!r}, "
                "so it cannot have approval prompts (ask_tier)."
            )
    return errors


def _impact(hass: HomeAssistant, policy: Policy) -> dict[str, dict[str, int]]:
    """Per profile: entities it can read, control directly and control after approval."""
    fb = FactsBuilder(hass)
    facts = [fb.facts(s.entity_id) for s in hass.states.async_all() if fb.usable(s.entity_id)]
    out: dict[str, dict[str, int]] = {}
    for name, profile in policy.profiles.items():
        counts = {"read": 0, "allow": 0, "ask": 0}
        for f in facts:
            if entity_tier(policy, profile, READ, f)[0] is not Tier.DENY:
                counts["read"] += 1
            tier = entity_tier(policy, profile, CONTROL, f)[0]
            if tier is Tier.ALLOW:
                counts["allow"] += 1
            elif tier is Tier.ASK and profile.ask_tier:
                counts["ask"] += 1
        out[name] = counts
    return out


def _choices(hass: HomeAssistant, fb: FactsBuilder) -> dict[str, list[dict[str, Any]]]:
    """Everything a rule can select, with how many entities each matches, for the pickers."""
    counts: dict[str, dict[str, int]] = {k: {} for k in ("labels", "areas", "floors", "integrations", "domains")}
    for state in hass.states.async_all():
        if not fb.usable(state.entity_id):
            continue
        f = fb.facts(state.entity_id)
        found: dict[str, list[str | None]] = {
            "labels": list(f.labels),
            "areas": [f.area_id],
            "floors": [f.floor_id],
            "integrations": [f.platform],
            "domains": [f.domain],
        }
        for kind, values in found.items():
            for value in values:
                if value is not None:
                    counts[kind][value] = counts[kind].get(value, 0) + 1
    names: dict[str, dict[str, str]] = {
        "labels": {label.label_id: label.name for label in fb.labels.async_list_labels()},
        "areas": {area.id: area.name for area in fb.areas.async_list_areas()},
        "floors": {floor.floor_id: floor.name for floor in fb.floors.async_list_floors()},
        "integrations": {p: integration_name(hass, p) for p in counts["integrations"]},
        "domains": {},
    }
    out: dict[str, list[dict[str, Any]]] = {}
    for kind, known in names.items():
        keys = set(known) | set(counts[kind])
        rows = [
            {"value": v, "label": sanitize_text(known.get(v, v), 64), "count": counts[kind].get(v, 0)} for v in keys
        ]
        out[kind] = sorted(rows, key=lambda r: (-r["count"], r["label"].casefold()))
    return out


def _policy_from(rt: Runtime, draft: dict[str, Any] | None) -> Policy:
    if draft is None:
        if rt.policy is None:
            raise PolicyError(rt.policy_error or "MCP Guard policy is invalid")
        return rt.policy
    return parse_policy(_candidate(rt, draft))


# ---- commands -------------------------------------------------------------------------------


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/policy/get"})
@callback
def ws_policy_get(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    from .mcp.tools import TOOLS  # noqa: PLC0415 - tools import the runtime; keep startup order simple

    policy = stored_policy(rt)
    fb = FactsBuilder(hass)
    connection.send_result(
        msg["id"],
        {
            "policy": policy,
            "yaml": dump_yaml(policy),
            "valid": rt.policy is not None,
            "error": rt.policy_error,
            "labels": dict(rt.entry.options.get(CONF_LABELS, {})),
            "tools": [{"name": t, "available": t in TOOLS} for t in sorted(TOOLS_ALL)],
            "usage": _usage(rt),
            "impact": _impact(hass, rt.policy) if rt.policy else {},
            "choices": _choices(hass, fb),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/policy/save",
        vol.Exclusive("policy", "source"): dict,
        vol.Exclusive("yaml", "source"): str,
        vol.Optional("validate_only", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_policy_save(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Validate (and unless `validate_only`, save) a whole policy from the builder or from YAML.

    Problems come back as `{"valid": false, "errors": [...]}` so the panel can list them all.
    """
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    source = "yaml" if "yaml" in msg else "builder"
    try:
        if "yaml" in msg:
            draft = parse_yaml(msg["yaml"])
        elif "policy" in msg:
            draft = msg["policy"]
        else:
            raise PolicyError("send policy or yaml")
        options = _candidate(rt, draft)
        policy = parse_policy(options)
    except PolicyError as err:
        connection.send_result(msg["id"], {"valid": False, "errors": [sanitize_text(str(err), 400)]})
        return
    if errors := _stranded(rt, policy):
        connection.send_result(msg["id"], {"valid": False, "errors": errors})
        return
    result = {"valid": True, "policy": draft, "yaml": dump_yaml(draft), "impact": _impact(hass, policy)}
    if msg["validate_only"]:
        connection.send_result(msg["id"], result)
        return
    user = connection.user
    try:
        rec = await rt.audit.begin(
            AuditRecord(
                event="policy_changed",
                approver=sanitize_text(user.name or user.id, 64),
                outcome="ok",
                detail={"source": source, "profiles": sorted(policy.profiles)},
            ),
            flush=True,
        )
    except Exception:  # noqa: BLE001 - a policy change must be on record before it applies
        connection.send_error(msg["id"], "audit_unavailable", "audit storage is unavailable")
        return
    rt.audit.finish(rec)
    # Saving options reloads the entry, which rebuilds the policy from them. Unlocks cross that
    # reload (§10.8); an unchanged save starts no reload, so nothing is left behind for a later one.
    access.stash_unlocks(rt)
    if not hass.config_entries.async_update_entry(rt.entry, options=options):
        access.drop_stash(rt)
    connection.send_result(msg["id"], {**result, "saved": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/policy/entities",
        vol.Required("profile"): str,
        vol.Optional("policy"): dict,  # an unsaved draft to evaluate instead of the live policy
    }
)
@callback
def ws_policy_entities(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Every entity with this profile's read and control tier and the rule behind it.

    Columnar to stay small with thousands of entities. Admin panel only: agents never get counts
    or reasons for what they cannot see (P5).
    """
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    try:
        policy = _policy_from(rt, msg.get("policy"))
    except PolicyError as err:
        connection.send_error(msg["id"], "invalid_policy", sanitize_text(str(err), 400))
        return
    profile = policy.profiles.get(msg["profile"])
    if profile is None:
        connection.send_error(msg["id"], "invalid_profile", "unknown profile")
        return
    fb = FactsBuilder(hass)
    roles = {label_id: role for role, label_id in rt.entry.options.get(CONF_LABELS, {}).items()}
    anytime = rt.entry.options.get(CONF_LABELS, {}).get(LABEL_ANYTIME)
    rows: list[list[Any]] = []
    hidden: dict[str, int] = {}
    areas: dict[str, list[str | None]] = {}
    platforms: set[str] = set()
    for state in hass.states.async_all():
        eid = state.entity_id
        if not fb.usable(eid):
            hidden["ha_hidden"] = hidden.get("ha_hidden", 0) + 1
            continue
        f = fb.facts(eid)
        read, read_rule = entity_tier(policy, profile, READ, f)
        control, control_rule = entity_tier(policy, profile, CONTROL, f)
        if control is Tier.ASK and not profile.ask_tier:
            control, control_rule = Tier.DENY, "no_ask_tier"
        reason = deny_reason(policy, read_rule, f) if read is Tier.DENY else None
        if reason:
            hidden[reason] = hidden.get(reason, 0) + 1
        if f.area_id and f.area_id not in areas and (area := fb.areas.async_get_area(f.area_id)):
            areas[f.area_id] = [sanitize_text(area.name, 64), f.floor_id]
        if f.platform:
            platforms.add(f.platform)
        rows.append(
            [
                eid,
                sanitize_text(state.name, 80),
                f.area_id,
                f.platform,
                read.label,
                read_rule if read is not Tier.DENY else reason,
                control.label,
                control_rule,
                sorted(roles[label] for label in f.labels if label in roles and roles[label] != LABEL_ANYTIME),
                anytime is not None and anytime in f.labels,
            ]
        )
    rows.sort(key=lambda r: r[0])
    connection.send_result(
        msg["id"],
        {
            "profile": profile.name,
            "columns": [
                "entity_id",
                "name",
                "area",
                "integration",
                "read",
                "read_rule",
                "control",
                "control_rule",
                "ai",
                "anytime",
            ],
            "rows": rows,
            "hidden": hidden,
            "areas": areas,
            "floors": {f.floor_id: sanitize_text(f.name, 64) for f in fb.floors.async_list_floors()},
            "integrations": {p: integration_name(hass, p) for p in sorted(platforms)},
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/labels/apply",
        vol.Required("entity_ids"): vol.All([vol.All(str, vol.Length(max=255))], vol.Length(min=1, max=MAX_BULK)),
        vol.Optional("role"): vol.Any(None, vol.In(LABEL_ROLES)),
        vol.Optional("anytime"): bool,
    }
)
@websocket_api.async_response
async def ws_labels_apply(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Set entities' AI role (exactly one, or none) and/or their AI anytime label, keeping other labels.

    `role` (when given) replaces the AI role label; `anytime` (when given) adds or removes AI anytime,
    which is orthogonal to the role (§10.8). This edits HA's entity registry directly, like the
    Entities page would. Entities without a registry entry cannot carry labels and are skipped.
    """
    if (rt := _rt(hass, connection, msg["id"])) is None:
        return
    if "role" not in msg and "anytime" not in msg:
        connection.send_error(msg["id"], "invalid_format", "give role, anytime or both")
        return
    label_ids: dict[str, str] = dict(rt.entry.options.get(CONF_LABELS, {}))
    labels = lr.async_get(hass)
    managed = {label_ids[r] for r in LABEL_ROLES if r in label_ids and labels.async_get_label(label_ids[r])}
    role = msg.get("role")
    target = label_ids.get(role) if role else None
    if role and (target is None or target not in managed):
        connection.send_error(msg["id"], "missing_label", "the AI label for this role no longer exists")
        return
    anytime = label_ids.get(LABEL_ANYTIME)
    if "anytime" in msg and (anytime is None or labels.async_get_label(anytime) is None):
        connection.send_error(msg["id"], "missing_label", "the AI anytime label no longer exists")
        return
    reg = er.async_get(hass)
    changed, skipped = [], 0
    for eid in dict.fromkeys(msg["entity_ids"]):
        entry = reg.async_get(eid)
        if entry is None or entry.platform == DOMAIN:
            skipped += 1  # no registry entry, or one of MCP Guard's own (always AI never)
            continue
        new = set(entry.labels)
        if "role" in msg:
            new = (new - managed) | ({target} if target else set())
        if "anytime" in msg and anytime is not None:
            new = new | {anytime} if msg["anytime"] else new - {anytime}
        if new != set(entry.labels):
            reg.async_update_entity(eid, labels=new)
            changed.append(eid)
    user = connection.user
    rt.audit.event(
        "labels_changed",
        approver=sanitize_text(user.name or user.id, 64),
        resolved_entities=changed[:200],
        detail={"role": role, "anytime": msg.get("anytime"), "changed": len(changed), "skipped": skipped},
    )
    connection.send_result(msg["id"], {"changed": len(changed), "skipped": skipped})
