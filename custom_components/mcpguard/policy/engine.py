"""Policy evaluation (plan §10).

Pure logic: callers pass `EntityFacts` built from HA's registries (see
`facts.py`), so every rule here is testable without a running HA.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import time
from enum import IntEnum

from ..const import ALWAYS_DENIED_DOMAINS, DENIED_COVER_CLASSES


class Tier(IntEnum):
    """Ordered by strictness, so max() is the strictest."""

    ALLOW = 0
    ASK = 1
    DENY = 2

    @property
    def label(self) -> str:
        return self.name.lower()


READ = "read"
CONTROL = "control"
VERBS = (READ, CONTROL)


@dataclass(frozen=True, slots=True)
class EntityFacts:
    """What policy needs to know about one entity."""

    entity_id: str
    labels: frozenset[str] = frozenset()  # entity ∪ device ∪ area labels (§10.2)
    area_id: str | None = None
    floor_id: str | None = None
    device_class: str | None = None
    own: bool = False  # one of MCP Guard's own entities
    platform: str | None = None  # the integration that provides the entity (registry platform)

    @property
    def domain(self) -> str:
        return self.entity_id.partition(".")[0]


@dataclass(frozen=True, slots=True)
class Selector:
    """Matches entities by label (preferred), area, floor, integration, domain or entity ID."""

    labels: frozenset[str] = frozenset()
    areas: frozenset[str] = frozenset()
    floors: frozenset[str] = frozenset()
    integrations: frozenset[str] = frozenset()
    domains: frozenset[str] = frozenset()
    entity_ids: frozenset[str] = frozenset()

    def matches(self, e: EntityFacts) -> bool:
        return bool(
            (self.labels & e.labels)
            or (e.area_id is not None and e.area_id in self.areas)
            or (e.floor_id is not None and e.floor_id in self.floors)
            or (e.platform is not None and e.platform in self.integrations)
            or e.domain in self.domains
            or e.entity_id in self.entity_ids
        )

    def describe(self, e: EntityFacts) -> str:
        """The first selector part that matched, for the audit `rule` field."""
        if hit := sorted(self.labels & e.labels):
            return f"label:{hit[0]}"
        if e.area_id in self.areas:
            return f"area:{e.area_id}"
        if e.floor_id in self.floors:
            return f"floor:{e.floor_id}"
        if e.platform in self.integrations:
            return f"integration:{e.platform}"
        if e.domain in self.domains:
            return f"domain:{e.domain}"
        return f"entity:{e.entity_id}"


@dataclass(frozen=True, slots=True)
class ScriptRule:
    entity_id: str
    tier: Tier  # ALLOW or ASK; scripts are never allow by default (§9.7)


@dataclass(frozen=True, slots=True)
class Profile:
    name: str
    read: dict[Tier, Selector] = field(default_factory=dict)
    control: dict[Tier, Selector] = field(default_factory=dict)
    scripts: tuple[ScriptRule, ...] = ()
    tools: frozenset[str] | None = None  # None = default set for the profile
    ask_tier: bool = True

    def rules(self, verb: str) -> dict[Tier, Selector]:
        return self.read if verb == READ else self.control


@dataclass(frozen=True, slots=True)
class Limits:
    entities_per_call: int = 10
    control_calls_per_hour: int = 30
    read_calls_per_minute: int = 60


@dataclass(frozen=True, slots=True)
class QuietHours:
    """Built-in schedule for Quiet mode (§10.8): the mode switches at `start` and `end`."""

    start: time
    end: time

    def contains(self, now: time) -> bool:
        if self.start <= self.end:
            return self.start <= now < self.end
        return now >= self.start or now < self.end  # spans midnight


@dataclass(frozen=True, slots=True)
class Approvals:
    expiry_seconds: int = 300
    quiet_hours: QuietHours | None = None
    batch_max_actions: int = 5
    unlock_hours: int = 2  # §10.8: how long an unlock tap opens one connection


@dataclass(frozen=True, slots=True)
class Policy:
    profiles: dict[str, Profile]
    never_labels: frozenset[str]
    limits: Limits = Limits()
    anytime_labels: frozenset[str] = frozenset()  # §10.8: usable while a connection is locked
    approvals: Approvals = Approvals()


@dataclass(frozen=True, slots=True)
class Decision:
    tier: Tier
    reason: str  # "policy" | "disabled" | "empty" | "quiet" | "no_ask_tier" | "ok" | "no_policy"
    rule: str | None = None
    entity_tiers: dict[str, Tier] = field(default_factory=dict)

    @property
    def allowed(self) -> bool:
        return self.tier is Tier.ALLOW


def is_invariant_denied(e: EntityFacts, never_labels: frozenset[str]) -> bool:
    """I2: always-denied domains, special covers, AI never, MCP Guard's own entities."""
    if e.own or e.domain in ALWAYS_DENIED_DOMAINS:
        return True
    if e.domain == "cover" and e.device_class in DENIED_COVER_CLASSES:
        return True
    return bool(e.labels & never_labels)


def deny_reason(policy: Policy, rule: str, e: EntityFacts) -> str:
    """Why a denied entity is denied, in the panel's terms (not shown to agents, P5)."""
    if rule == "invariant":
        if e.own:
            return "mcpguard"
        if e.labels & policy.never_labels:
            return "never_label"
        return "denied_domain"
    if rule == "locked":
        return "locked"
    return "unlabelled" if rule == "default" else "profile_rule"


def entity_tier(
    policy: Policy, profile: Profile, verb: str, e: EntityFacts, *, locked: bool = False
) -> tuple[Tier, str]:
    """Tier for one entity: default deny; last matching rule in allow, ask, deny order wins.

    Control applies only to visible entities: a denied read also denies control,
    with rule `read_denied` (§12.1). Agents can never act on what they cannot see.
    A locked connection (§10.8) only reaches `AI anytime` entities; the label never
    widens what the profile allows.
    """
    if is_invariant_denied(e, policy.never_labels):
        return Tier.DENY, "invariant"
    if locked and not e.labels & policy.anytime_labels:
        return Tier.DENY, "locked"
    if verb == CONTROL and entity_tier(policy, profile, READ, e, locked=locked)[0] is Tier.DENY:
        return Tier.DENY, "read_denied"
    tier, rule = Tier.DENY, "default"
    for t in (Tier.ALLOW, Tier.ASK, Tier.DENY):
        sel = profile.rules(verb).get(t)
        if sel is not None and sel.matches(e):
            tier, rule = t, sel.describe(e)
    return tier, rule


def is_visible(policy: Policy | None, profile: Profile, e: EntityFacts, *, locked: bool = False) -> bool:
    """§12.1: visible if the read tier is allow or ask."""
    if policy is None:
        return False
    return entity_tier(policy, profile, READ, e, locked=locked)[0] is not Tier.DENY


def evaluate(
    policy: Policy | None,
    profile: Profile,
    verb: str,
    entities: Iterable[EntityFacts],
    *,
    enabled: bool,
    quiet: bool = False,
    locked: bool = False,
    allow_ask: bool = True,
) -> Decision:
    """§10.6: the strictest tier across the resolved set, plus invariants I5, I6, I8.

    Static tokens pass `allow_ask=False` (§7.8): ASK becomes DENY even if the
    profile later gains an ask tier. `locked` limits the set to `AI anytime` entities and
    `quiet` (Quiet mode) turns asks into denies, because nobody is there to approve (§10.8).
    """
    if not enabled:
        return Decision(Tier.DENY, "disabled")
    if policy is None:
        return Decision(Tier.DENY, "no_policy")  # I8
    ents = list(entities)
    if not ents:
        return Decision(Tier.DENY, "empty")  # I6

    tiers: dict[str, Tier] = {}
    worst, worst_rule = Tier.ALLOW, None
    for e in ents:
        t, rule = entity_tier(policy, profile, verb, e, locked=locked)
        tiers[e.entity_id] = t
        if worst_rule is None or t > worst:
            worst, worst_rule = t, rule
    if worst is Tier.DENY:
        return Decision(Tier.DENY, "policy", worst_rule, tiers)

    decision, reason = worst, "ok"
    if verb == CONTROL and len(ents) > policy.limits.entities_per_call and decision < Tier.ASK:
        decision, worst_rule = Tier.ASK, "limit:entities_per_call"  # I5
    if decision is Tier.ASK:
        if not profile.ask_tier or not allow_ask:
            return Decision(Tier.DENY, "no_ask_tier", worst_rule, tiers)
        if quiet:
            return Decision(Tier.DENY, "quiet", worst_rule, tiers)
    return Decision(decision, reason, worst_rule, tiers)
