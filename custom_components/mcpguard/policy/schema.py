"""Options schema and parsing into a `Policy` (plan §10.3).

Options are JSON in the config entry. Any validation failure raises
`PolicyError`; the integration then holds no policy and denies everything (I8).
"""

from __future__ import annotations

from datetime import time
import re
from typing import Any, cast

import probatio as vol

from ..const import (
    CONF_APPROVALS,
    CONF_LABELS,
    CONF_LIMITS,
    CONF_PROFILES,
    DEFAULT_EXPIRY,
    LABEL_ANYTIME,
    LABEL_ASK,
    LABEL_CONTROL,
    LABEL_NEVER,
    LABEL_READ,
)
from .engine import Approvals, Limits, Policy, Profile, QuietHours, ScriptRule, Selector, Tier

TOOLS_ALL = frozenset(
    {
        "whoami",
        "list_entities",
        "get_state",
        "get_history",
        "list_areas",
        "control",
        "run_script",
        "get_proposal",
        "cancel_proposal",
        "get_logs",
    }
)
TOOLS_READ = frozenset({"whoami", "list_entities", "get_state", "get_history", "list_areas"})
TOOLS_DEFAULT = TOOLS_ALL - {"get_logs"}


class PolicyError(ValueError):
    """Options do not describe a valid policy."""


_IDS_SCHEMA = vol.Schema([vol.All(str, vol.Length(min=1, max=255))])


def _ids(value: Any) -> list[str]:
    return cast(list[str], _IDS_SCHEMA(value))


SELECTOR = vol.Schema(
    {
        vol.Optional("labels", default=list): _ids,
        vol.Optional("areas", default=list): _ids,
        vol.Optional("floors", default=list): _ids,
        vol.Optional("integrations", default=list): _ids,
        vol.Optional("domains", default=list): _ids,
        vol.Optional("entity_ids", default=list): _ids,
    }
)
VERB_RULES = vol.Schema({vol.Optional(t): SELECTOR for t in ("allow", "ask", "deny")})
SCRIPT = vol.Schema(
    {
        vol.Required("entity_id"): vol.All(str, vol.Match(r"^script\.[a-z0-9_]+$")),
        vol.Required("tier"): vol.In(["allow", "ask"]),
    }
)
PROFILE = vol.Schema(
    {
        vol.Optional("inherit"): str,
        vol.Optional("read"): VERB_RULES,
        vol.Optional("control"): VERB_RULES,
        vol.Optional("scripts"): [SCRIPT],
        vol.Optional("tools"): [vol.In(sorted(TOOLS_ALL))],
        vol.Optional("ask_tier"): bool,
    }
)


_HHMM = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def valid_hhmm(value: object) -> bool:
    """Strict 24-hour HH:MM (00:00-23:59)."""
    return isinstance(value, str) and _HHMM.fullmatch(value) is not None


def _hhmm(value: Any) -> str:
    if not valid_hhmm(value):
        raise vol.Invalid("expected HH:MM (00:00-23:59)")
    return cast(str, value)


OPTIONS = vol.Schema(
    {
        vol.Required(CONF_PROFILES): vol.All(
            vol.Schema({vol.Match(r"^[a-z][a-z0-9_]{0,31}$"): PROFILE}), vol.Length(min=1)
        ),
        vol.Required(CONF_LABELS): vol.Schema({str: vol.All(str, vol.Length(min=1, max=255))}),
        vol.Optional(CONF_LIMITS, default=dict): vol.Schema(
            {
                vol.Optional("entities_per_call", default=10): vol.All(int, vol.Range(1, 50)),
                vol.Optional("control_calls_per_hour", default=30): vol.All(int, vol.Range(1, 1000)),
                vol.Optional("read_calls_per_minute", default=60): vol.All(int, vol.Range(1, 600)),
            }
        ),
        vol.Optional(CONF_APPROVALS, default=dict): vol.Schema(
            {
                vol.Optional("expiry_seconds", default=DEFAULT_EXPIRY): vol.All(int, vol.Range(60, 900)),
                vol.Optional("quiet_hours", default=None): vol.Any(
                    None, {vol.Required("start"): _hhmm, vol.Required("end"): _hhmm}
                ),
                vol.Optional("batch_max_actions", default=5): vol.All(int, vol.Range(1, 5)),
                vol.Optional("unlock_hours", default=2): vol.All(int, vol.Range(1, 24)),
            }
        ),
    },
    extra=vol.ALLOW_EXTRA,  # approvers, clients and other non-policy settings live alongside
)


def _selector(raw: dict[str, list[str]]) -> Selector:
    return Selector(**{k: frozenset(v) for k, v in raw.items()})


def _verb(raw: dict[str, Any] | None) -> dict[Tier, Selector]:
    return {Tier[k.upper()]: _selector(v) for k, v in (raw or {}).items()}


def _merge_profile(parent: dict[str, Any], child: dict[str, Any]) -> dict[str, Any]:
    """Merge a child profile over its resolved parent (§10.3).

    `read` and `control` merge per tier key (child selector replaces the parent's
    selector for that key); other fields, including lists, replace wholesale.
    """
    merged = dict(parent)
    for key, value in child.items():
        if key == "inherit":
            continue
        if key in ("read", "control") and isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    return merged


def _resolve_inherit(profiles: dict[str, dict[str, Any]], name: str, seen: tuple[str, ...] = ()) -> dict[str, Any]:
    if name in seen:
        raise PolicyError(f"profile inheritance cycle: {' -> '.join((*seen, name))}")
    raw = profiles.get(name)
    if raw is None:
        raise PolicyError(f"unknown profile {name!r}")
    parent = raw.get("inherit")
    if parent is None:
        return raw
    return _merge_profile(_resolve_inherit(profiles, parent, (*seen, name)), raw)


def parse_policy(options: dict[str, Any]) -> Policy:
    """Validate options and build the policy. Raises `PolicyError`."""
    try:
        opts = OPTIONS(options)
    except vol.Invalid as err:
        raise PolicyError(str(err)) from err

    profiles: dict[str, Profile] = {}
    for name in opts[CONF_PROFILES]:
        raw = _resolve_inherit(opts[CONF_PROFILES], name)
        tools = raw.get("tools")
        scripts = tuple(ScriptRule(s["entity_id"], Tier[s["tier"].upper()]) for s in raw.get("scripts", []))
        script_ids = [rule.entity_id for rule in scripts]
        if len(script_ids) != len(set(script_ids)):
            raise PolicyError(f"duplicate script in profile {name!r}")
        profiles[name] = Profile(
            name=name,
            read=_verb(raw.get("read")),
            control=_verb(raw.get("control")),
            scripts=scripts,
            tools=frozenset(tools) if tools is not None else None,
            ask_tier=raw.get("ask_tier", True),
        )

    never = opts[CONF_LABELS].get(LABEL_NEVER)
    if not never:
        raise PolicyError("the AI never label is not configured")
    appr = opts[CONF_APPROVALS]
    qh = appr["quiet_hours"]
    return Policy(
        profiles=profiles,
        never_labels=frozenset({never}),
        limits=Limits(**opts[CONF_LIMITS]),
        approvals=Approvals(
            expiry_seconds=appr["expiry_seconds"],
            quiet_hours=QuietHours(time.fromisoformat(qh["start"]), time.fromisoformat(qh["end"])) if qh else None,
            batch_max_actions=appr["batch_max_actions"],
            unlock_hours=appr["unlock_hours"],
        ),
        # A missing AI anytime label only means nothing is reachable while locked (§10.8).
        anytime_labels=frozenset({a} if (a := opts[CONF_LABELS].get(LABEL_ANYTIME)) else ()),
    )


def profile_tools(profile: Profile) -> frozenset[str]:
    """§9.11: tools available to a profile. `get_logs` only when listed explicitly."""
    tools = profile.tools if profile.tools is not None else TOOLS_DEFAULT
    if not profile.ask_tier:
        tools = tools - {"get_proposal", "cancel_proposal"}
    return tools & TOOLS_ALL


def default_policy_options(labels: dict[str, str]) -> dict[str, Any]:
    """§10.3 defaults, referencing the label IDs the config flow actually created."""
    read, control, ask = labels[LABEL_READ], labels[LABEL_CONTROL], labels[LABEL_ASK]
    return {
        CONF_LABELS: dict(labels),
        CONF_PROFILES: {
            "claude_chat": {
                "read": {"allow": {"labels": [read, control, ask]}},
                "control": {"allow": {"labels": [control]}, "ask": {"labels": [ask]}},
                "scripts": [],
            },
            "claude_code": {"inherit": "claude_chat"},
            "log_agent": {
                "read": {"allow": {"labels": [read]}},
                "tools": ["whoami", "list_entities", "get_state", "get_history", "list_areas", "get_logs"],
                "ask_tier": False,
            },
        },
        CONF_LIMITS: {"entities_per_call": 10, "control_calls_per_hour": 30, "read_calls_per_minute": 60},
        CONF_APPROVALS: {
            "expiry_seconds": DEFAULT_EXPIRY,
            "quiet_hours": None,
            "batch_max_actions": 5,
            "unlock_hours": 2,
        },
    }
