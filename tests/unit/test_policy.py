"""Policy engine and options schema (plan §10, §20.1)."""

from __future__ import annotations

from datetime import time

import pytest

from custom_components.mcpguard.policy.engine import (
    CONTROL,
    READ,
    EntityFacts,
    Tier,
    evaluate,
    is_visible,
)
from custom_components.mcpguard.policy.schema import (
    PolicyError,
    default_policy_options,
    parse_policy,
    profile_tools,
)

LABELS = {
    "ai_read": "ai_read",
    "ai_control": "ai_control",
    "ai_ask": "ai_ask",
    "ai_never": "ai_never",
    "ai_protected": "ai_protected",
}
NOON = time(12, 0)


@pytest.fixture
def policy():
    return parse_policy(default_policy_options(LABELS))


def e(entity_id: str, *labels: str, **kw) -> EntityFacts:
    return EntityFacts(entity_id=entity_id, labels=frozenset(labels), **kw)


def ev(policy, verb, *ents, profile="claude_chat", enabled=True, now=NOON, allow_ask=True):
    return evaluate(policy, policy.profiles[profile], verb, ents, enabled=enabled, now=now, allow_ask=allow_ask)


def test_default_deny(policy) -> None:
    assert ev(policy, READ, e("light.a")).tier is Tier.DENY
    assert ev(policy, CONTROL, e("light.a", "ai_read")).tier is Tier.DENY


def test_label_tiers(policy) -> None:
    assert ev(policy, READ, e("light.a", "ai_read")).tier is Tier.ALLOW
    assert ev(policy, CONTROL, e("light.a", "ai_control")).tier is Tier.ALLOW
    assert ev(policy, CONTROL, e("switch.a", "ai_ask")).tier is Tier.ASK
    assert ev(policy, READ, e("switch.a", "ai_ask")).tier is Tier.ALLOW


def test_strictest_across_set(policy) -> None:
    d = ev(policy, CONTROL, e("light.a", "ai_control"), e("switch.b", "ai_ask"))
    assert d.tier is Tier.ASK and d.rule == "label:ai_ask"
    assert ev(policy, CONTROL, e("light.a", "ai_control"), e("switch.c")).tier is Tier.DENY


def test_deny_evaluates_remaining_entities(policy) -> None:
    d = ev(
        policy,
        CONTROL,
        e("light.a", "ai_control"),
        e("switch.b", "ai_control", "ai_never"),
        e("light.c", "ai_control"),
    )
    assert (d.tier, d.reason) == (Tier.DENY, "policy")
    assert d.entity_tiers == {
        "light.a": Tier.ALLOW,
        "switch.b": Tier.DENY,
        "light.c": Tier.ALLOW,
    }
    first = ev(policy, READ, e("lock.front", "ai_read"), e("light.a", "ai_read"))
    assert first.entity_tiers == {"lock.front": Tier.DENY, "light.a": Tier.ALLOW}


def test_ask_beats_allow_when_both_labels(policy) -> None:
    assert ev(policy, CONTROL, e("light.a", "ai_control", "ai_ask")).tier is Tier.ASK


@pytest.mark.parametrize(
    "facts",
    [
        e("lock.front", "ai_control"),
        e("camera.door", "ai_read"),
        e("script.x", "ai_control"),
        e("input_boolean.x", "ai_control"),
        e("light.a", "ai_control", "ai_never"),
        e("switch.mcpguard_enabled", "ai_control", own=True),
        e("cover.garage", "ai_control", device_class="garage"),
    ],
)
def test_invariant_denied(policy, facts) -> None:
    """I2: always-denied domains, AI never, own entities, garage covers."""
    assert ev(policy, READ, facts).tier is Tier.DENY
    assert ev(policy, CONTROL, facts).tier is Tier.DENY
    assert not is_visible(policy, policy.profiles["claude_chat"], facts)


def test_plain_cover_not_denied(policy) -> None:
    assert ev(policy, CONTROL, e("cover.blind", "ai_control", device_class="shade")).tier is Tier.ALLOW


def test_empty_set_denied(policy) -> None:
    """I6."""
    assert ev(policy, CONTROL).reason == "empty"


def test_kill_switch(policy) -> None:
    d = ev(policy, READ, e("light.a", "ai_read"), enabled=False)
    assert (d.tier, d.reason) == (Tier.DENY, "disabled")


def test_no_policy_denies() -> None:
    """I8."""
    from custom_components.mcpguard.policy.engine import Profile

    d = evaluate(None, Profile("x"), READ, [e("light.a")], enabled=True, now=NOON)
    assert (d.tier, d.reason) == (Tier.DENY, "no_policy")


def test_disabled_checked_before_no_policy() -> None:
    from custom_components.mcpguard.policy.engine import Profile

    d = evaluate(None, Profile("x"), READ, [e("light.a")], enabled=False, now=NOON)
    assert (d.tier, d.reason) == (Tier.DENY, "disabled")
    assert evaluate(None, Profile("x"), READ, [], enabled=False, now=NOON).reason == "disabled"


def test_entity_cap_forces_ask(policy) -> None:
    """I5: more than entities_per_call (10) → at least ask."""
    ents = [e(f"light.l{i}", "ai_control") for i in range(11)]
    d = ev(policy, CONTROL, *ents)
    assert d.tier is Tier.ASK and d.rule == "limit:entities_per_call"
    assert ev(policy, CONTROL, *ents[:10]).tier is Tier.ALLOW
    assert ev(policy, READ, *[e(f"light.l{i}", "ai_read") for i in range(11)]).tier is Tier.ALLOW
    static = ev(policy, CONTROL, *ents, allow_ask=False)
    assert (static.tier, static.reason) == (Tier.DENY, "no_ask_tier")


def test_quiet_hours_turn_ask_into_deny() -> None:
    opts = default_policy_options(LABELS)
    opts["approvals"]["quiet_hours"] = {"start": "22:30", "end": "07:00"}
    policy = parse_policy(opts)
    d = ev(policy, CONTROL, e("switch.a", "ai_ask"), now=time(23, 0))
    assert (d.tier, d.reason) == (Tier.DENY, "quiet_hours")
    assert ev(policy, CONTROL, e("switch.a", "ai_ask"), now=time(6, 59)).reason == "quiet_hours"
    assert ev(policy, CONTROL, e("switch.a", "ai_ask"), now=time(7, 0)).tier is Tier.ASK
    assert ev(policy, CONTROL, e("light.a", "ai_control"), now=time(23, 0)).tier is Tier.ALLOW


def test_no_ask_tier_profile(policy) -> None:
    d = ev(policy, CONTROL, e("switch.a", "ai_ask", "ai_read"), profile="log_agent")
    assert d.tier is Tier.DENY


def test_no_ask_tier_profile_denies_ask_with_reason() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["no_ask"] = {
        "control": {"ask": {"labels": ["ai_ask"]}},
        "ask_tier": False,
    }
    policy = parse_policy(opts)
    d = ev(policy, CONTROL, e("switch.a", "ai_ask"), profile="no_ask")
    assert (d.tier, d.reason) == (Tier.DENY, "no_ask_tier")
    assert ev(policy, CONTROL, e("light.a", "ai_control"), profile="no_ask").tier is Tier.DENY


def test_static_no_ask_turns_ask_into_deny(policy) -> None:
    d = ev(policy, CONTROL, e("switch.a", "ai_ask"), allow_ask=False)
    assert (d.tier, d.reason) == (Tier.DENY, "no_ask_tier")
    allowed = ev(policy, CONTROL, e("light.a", "ai_control"), allow_ask=False)
    assert allowed.tier is Tier.ALLOW
    # The default still allows ask for OAuth connections.
    assert ev(policy, CONTROL, e("switch.a", "ai_ask")).tier is Tier.ASK


def test_selectors_area_floor_domain_entity() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["claude_chat"]["read"] = {
        "allow": {"areas": ["kitchen"], "floors": ["up"], "domains": ["sensor"], "entity_ids": ["fan.x"]},
        "deny": {"entity_ids": ["sensor.secret"]},
    }
    policy = parse_policy(opts)
    assert ev(policy, READ, e("light.k", area_id="kitchen")).rule == "area:kitchen"
    assert ev(policy, READ, e("light.u", floor_id="up")).tier is Tier.ALLOW
    assert ev(policy, READ, e("sensor.t")).tier is Tier.ALLOW
    assert ev(policy, READ, e("fan.x")).tier is Tier.ALLOW
    assert ev(policy, READ, e("sensor.secret")).tier is Tier.DENY


def test_inheritance(policy) -> None:
    assert policy.profiles["claude_code"].control == policy.profiles["claude_chat"].control


def test_inheritance_deep_merges_verb_maps() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["child"] = {
        "inherit": "claude_chat",
        "control": {"ask": {"labels": ["ai_read"]}},
    }
    opts["profiles"]["grandchild"] = {
        "inherit": "child",
        "read": {"deny": {"entity_ids": ["sensor.secret"]}},
    }
    policy = parse_policy(opts)
    parent, child, grandchild = (
        policy.profiles["claude_chat"],
        policy.profiles["child"],
        policy.profiles["grandchild"],
    )
    assert child.read == parent.read
    assert child.control[Tier.ALLOW] == parent.control[Tier.ALLOW]
    assert child.control[Tier.ASK].labels == frozenset({"ai_read"})
    assert child.control[Tier.ASK] != parent.control[Tier.ASK]
    # A matching ask in the child replaces the parent selector; it does not merge labels.
    assert ev(policy, CONTROL, e("switch.a", "ai_ask"), profile="child").tier is Tier.DENY
    assert ev(policy, CONTROL, e("switch.a", "ai_read"), profile="child").tier is Tier.ASK
    # Grandchild preserves child's control map and adds its own read deny.
    assert grandchild.control == child.control
    assert grandchild.read[Tier.ALLOW] == parent.read[Tier.ALLOW]
    assert ev(policy, READ, e("sensor.secret", "ai_read"), profile="grandchild").tier is Tier.DENY


def test_inheritance_lists_replace() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["claude_chat"]["scripts"] = [{"entity_id": "script.parent", "tier": "ask"}]
    opts["profiles"]["claude_chat"]["tools"] = ["whoami", "list_entities", "get_state"]
    opts["profiles"]["child"] = {
        "inherit": "claude_chat",
        "scripts": [{"entity_id": "script.child", "tier": "allow"}],
        "tools": ["whoami"],
    }
    policy = parse_policy(opts)
    child = policy.profiles["child"]
    assert [s.entity_id for s in child.scripts] == ["script.child"]
    assert child.tools == frozenset({"whoami"})


def test_inheritance_cycle_rejected() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["a"] = {"inherit": "b"}
    opts["profiles"]["b"] = {"inherit": "a"}
    with pytest.raises(PolicyError, match="cycle"):
        parse_policy(opts)


@pytest.mark.parametrize("bad", ["22:30:00", "22:30:00.000", "7:00", "24:00", "22:60", "2230", " 22:30", "22:30Z"])
def test_quiet_hours_requires_strict_hhmm(bad: str) -> None:
    opts = default_policy_options(LABELS)
    opts["approvals"]["quiet_hours"] = {"start": bad, "end": "07:00"}
    with pytest.raises(PolicyError):
        parse_policy(opts)


@pytest.mark.parametrize(("start", "end"), [("00:00", "23:59"), ("22:30", "07:00")])
def test_quiet_hours_accepts_strict_hhmm(start: str, end: str) -> None:
    opts = default_policy_options(LABELS)
    opts["approvals"]["quiet_hours"] = {"start": start, "end": end}
    policy = parse_policy(opts)
    qh = policy.approvals.quiet_hours
    assert qh is not None and qh.start == time.fromisoformat(start) and qh.end == time.fromisoformat(end)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda o: o.pop("profiles"),
        lambda o: o["profiles"].update({"Bad Name": {}}),
        lambda o: o["labels"].pop("ai_never"),
        lambda o: o["approvals"].update({"quiet_hours": {"start": "25:00", "end": "07:00"}}),
        lambda o: o["profiles"]["claude_chat"].update({"scripts": [{"entity_id": "light.x", "tier": "ask"}]}),
        lambda o: o["profiles"]["claude_chat"]["control"].update({"maybe": {}}),
    ],
)
def test_invalid_options(mutate) -> None:
    opts = default_policy_options(LABELS)
    mutate(opts)
    with pytest.raises(PolicyError):
        parse_policy(opts)


def test_profile_tools(policy) -> None:
    assert "get_logs" not in profile_tools(policy.profiles["claude_chat"])
    log = profile_tools(policy.profiles["log_agent"])
    assert "get_logs" in log and "control" not in log and "get_proposal" not in log
