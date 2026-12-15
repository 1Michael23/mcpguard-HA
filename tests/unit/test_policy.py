"""Policy engine and options schema (plan §10, §20.1)."""

from __future__ import annotations

from datetime import time

import pytest

from custom_components.mcpguard.approvals.words import WORDS, code_words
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
from custom_components.mcpguard.readfilter import (
    ALWAYS_DROPPED,
    ATTRIBUTES,
    filter_attributes,
    sanitize_text,
    state_value,
)
from custom_components.mcpguard.resolve import TargetError, normalise_entity_ids

LABELS = {
    "ai_read": "ai_read",
    "ai_control": "ai_control",
    "ai_ask": "ai_ask",
    "ai_never": "ai_never",
    "ai_protected": "ai_protected",
    "ai_anytime": "ai_anytime",
}


@pytest.fixture
def policy():
    return parse_policy(default_policy_options(LABELS))


def e(entity_id: str, *labels: str, **kw) -> EntityFacts:
    return EntityFacts(entity_id=entity_id, labels=frozenset(labels), **kw)


def ev(policy, verb, *ents, profile="claude_chat", enabled=True, quiet=False, locked=False, allow_ask=True):
    return evaluate(
        policy, policy.profiles[profile], verb, ents, enabled=enabled, quiet=quiet, locked=locked, allow_ask=allow_ask
    )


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

    d = evaluate(None, Profile("x"), READ, [e("light.a")], enabled=True)
    assert (d.tier, d.reason) == (Tier.DENY, "no_policy")


def test_disabled_checked_before_no_policy() -> None:
    from custom_components.mcpguard.policy.engine import Profile

    d = evaluate(None, Profile("x"), READ, [e("light.a")], enabled=False)
    assert (d.tier, d.reason) == (Tier.DENY, "disabled")
    assert evaluate(None, Profile("x"), READ, [], enabled=False).reason == "disabled"


def test_entity_cap_forces_ask(policy) -> None:
    """I5: more than entities_per_call (10) → at least ask."""
    ents = [e(f"light.l{i}", "ai_control") for i in range(11)]
    d = ev(policy, CONTROL, *ents)
    assert d.tier is Tier.ASK and d.rule == "limit:entities_per_call"
    assert ev(policy, CONTROL, *ents[:10]).tier is Tier.ALLOW
    assert ev(policy, READ, *[e(f"light.l{i}", "ai_read") for i in range(11)]).tier is Tier.ALLOW
    static = ev(policy, CONTROL, *ents, allow_ask=False)
    assert (static.tier, static.reason) == (Tier.DENY, "no_ask_tier")


def test_quiet_mode_turns_ask_into_deny(policy) -> None:
    d = ev(policy, CONTROL, e("switch.a", "ai_ask"), quiet=True)
    assert (d.tier, d.reason) == (Tier.DENY, "quiet")
    assert ev(policy, CONTROL, e("switch.a", "ai_ask")).tier is Tier.ASK
    assert ev(policy, CONTROL, e("light.a", "ai_control"), quiet=True).tier is Tier.ALLOW
    assert ev(policy, CONTROL, e("light.a", "ai_control", "ai_ask"), quiet=True).reason == "quiet"


def test_quiet_mode_applies_to_entity_limit_asks(policy) -> None:
    ents = [e(f"light.l{i}", "ai_control") for i in range(11)]
    d = ev(policy, CONTROL, *ents, quiet=True)
    assert (d.tier, d.reason, d.rule) == (Tier.DENY, "quiet", "limit:entities_per_call")


def test_quiet_hours_window(policy) -> None:
    from custom_components.mcpguard.policy.engine import QuietHours

    qh = QuietHours(time(22, 30), time(7, 0))
    assert qh.contains(time(23, 0)) and qh.contains(time(6, 59))
    assert not qh.contains(time(7, 0)) and not qh.contains(time(12, 0))


def test_locked_reaches_only_anytime(policy) -> None:
    """§10.8: locked limits the set to AI anytime; the label never widens policy (B32)."""
    assert policy.anytime_labels == frozenset({"ai_anytime"})
    lamp = e("light.a", "ai_control")
    pump = e("switch.pump", "ai_control", "ai_anytime")
    assert ev(policy, CONTROL, lamp).tier is Tier.ALLOW
    locked = ev(policy, CONTROL, lamp, locked=True)
    assert (locked.tier, locked.rule) == (Tier.DENY, "locked")
    assert ev(policy, CONTROL, pump, locked=True).tier is Tier.ALLOW
    assert ev(policy, CONTROL, lamp, pump, locked=True).tier is Tier.DENY  # one locked entity denies all
    assert ev(policy, CONTROL, e("light.ro", "ai_read", "ai_anytime"), locked=True).tier is Tier.DENY
    assert ev(policy, READ, e("sensor.x", "ai_anytime"), locked=True).tier is Tier.DENY  # unlabelled stays hidden
    never = e("switch.n", "ai_control", "ai_never", "ai_anytime")
    assert ev(policy, CONTROL, never, locked=True).rule == "invariant"
    assert not is_visible(policy, policy.profiles["claude_chat"], lamp, locked=True)
    assert is_visible(policy, policy.profiles["claude_chat"], pump, locked=True)


def test_is_visible_without_policy() -> None:
    from custom_components.mcpguard.policy.engine import Profile

    profile = Profile("x")
    assert not is_visible(None, profile, e("light.a", "ai_read"))
    assert not is_visible(None, profile, e("light.a"))


def test_no_ask_tier_profile(policy) -> None:
    d = ev(policy, CONTROL, e("switch.a", "ai_ask", "ai_read"), profile="log_agent")
    assert d.tier is Tier.DENY


def test_no_ask_tier_profile_denies_ask_with_reason() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["no_ask"] = {
        "read": {"allow": {"labels": ["ai_ask"]}},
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


def test_control_requires_read(policy) -> None:
    """§12.1: a denied read also denies control, so agents cannot act on hidden entities."""
    opts = default_policy_options(LABELS)
    opts["profiles"]["write_only"] = {
        "read": {"allow": {"labels": ["ai_read"]}},
        "control": {"allow": {"labels": ["ai_control"]}, "ask": {"labels": ["ai_ask"]}},
    }
    policy = parse_policy(opts)
    d = ev(policy, CONTROL, e("light.a", "ai_control"), profile="write_only")
    assert (d.tier, d.rule) == (Tier.DENY, "read_denied")
    assert ev(policy, CONTROL, e("light.a", "ai_read", "ai_control"), profile="write_only").tier is Tier.ALLOW
    assert ev(policy, CONTROL, e("switch.a", "ai_read", "ai_ask"), profile="write_only").tier is Tier.ASK
    denied = ev(
        policy,
        CONTROL,
        e("light.a", "ai_control"),
        e("switch.b", "ai_read", "ai_control"),
        profile="write_only",
    )
    assert (denied.tier, denied.rule) == (Tier.DENY, "read_denied")
    assert denied.entity_tiers == {"light.a": Tier.DENY, "switch.b": Tier.ALLOW}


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
    opts = default_policy_options(LABELS)
    opts["profiles"]["self"] = {"inherit": "self"}
    with pytest.raises(PolicyError, match="cycle"):
        parse_policy(opts)


def test_inheritance_unknown_parent_rejected() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["child"] = {"inherit": "missing"}
    with pytest.raises(PolicyError, match="unknown profile"):
        parse_policy(opts)


def test_duplicate_profile_scripts_rejected() -> None:
    opts = default_policy_options(LABELS)
    opts["profiles"]["claude_chat"]["scripts"] = [
        {"entity_id": "script.cool", "tier": "allow"},
        {"entity_id": "script.cool", "tier": "ask"},
    ]
    with pytest.raises(PolicyError, match="duplicate script"):
        parse_policy(opts)


def test_empty_label_id_rejected() -> None:
    opts = default_policy_options(LABELS)
    opts["labels"]["ai_read"] = ""
    with pytest.raises(PolicyError):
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


# ---- §11.2 target normalisation ----------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        [""],
        ["light.a", ""],
        ["light.a,"],
        [",light.a"],
        [" , "],
        ["light." + "a" * 300],
    ],
)
def test_normalise_rejects_empty_segments_and_overlong_ids(value: list[str]) -> None:
    with pytest.raises(TargetError):
        normalise_entity_ids(value)


def test_normalise_strips_whitespace_and_splits_commas() -> None:
    assert normalise_entity_ids([" LIGHT.A , light.b ", "LIGHT.C"]) == ["light.a", "light.b", "light.c"]


# ---- §12 read filter ---------------------------------------------------------------------


def test_attribute_allowlists_match_spec() -> None:
    assert ATTRIBUTES["light"] == frozenset(
        {
            "brightness",
            "color_temp_kelvin",
            "min_color_temp_kelvin",
            "max_color_temp_kelvin",
            "supported_color_modes",
            "color_mode",
        }
    )
    assert ATTRIBUTES["switch"] == frozenset()
    assert ATTRIBUTES["fan"] == frozenset({"percentage", "preset_mode"})
    assert ATTRIBUTES["climate"] == frozenset(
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
    )
    assert ATTRIBUTES["humidifier"] == frozenset(
        {"humidity", "current_humidity", "min_humidity", "max_humidity", "mode"}
    )
    assert ATTRIBUTES["sensor"] == frozenset({"unit_of_measurement", "device_class", "state_class"})
    assert ATTRIBUTES["binary_sensor"] == frozenset({"device_class"})
    assert "vacuum" not in ATTRIBUTES


def test_always_dropped_attributes_are_never_returned() -> None:
    attrs = {key: "secret" for key in ALWAYS_DROPPED}
    attrs["brightness"] = 10
    assert filter_attributes("light", attrs) == {"brightness": 10}
    assert filter_attributes("sensor", {"unit_of_measurement": "C", **attrs}) == {"unit_of_measurement": "C"}


def test_sanitize_strips_all_bidi_zero_width_and_control_chars() -> None:
    dirty = "a\u202ab\u202ec\u2066d\u2069e\u200ff\u061cg\u200bh\u2060i\u00adjk\x00l\x07m\nn"
    assert sanitize_text(dirty) == "abcdefghijklm n"
    # Line separators and other whitespace are removed/collapsed too.
    assert sanitize_text("x\u2028y\u2029z\u00a0w") == "x y z w"
    assert state_value("ok\u202e\nforged") == "ok forged"


def test_attribute_values_are_sanitized_and_bounded() -> None:
    attrs = {
        "supported_color_modes": ["onoff", "color_temp\u202e"],
        "brightness": "12\u200b3",
        "color_temp_kelvin": 2700,
    }
    assert filter_attributes("light", attrs) == {
        "supported_color_modes": ["onoff", "color_temp"],
        "brightness": "123",
        "color_temp_kelvin": 2700,
    }
    many = list(range(100))
    assert filter_attributes("light", {"supported_color_modes": many}) == {"supported_color_modes": list(range(50))}


# ---- §7.6 two-word codes -----------------------------------------------------------------


def test_words_list_is_256_unique_lowercase_words() -> None:
    assert len(WORDS) == 256
    assert len(set(WORDS)) == 256
    assert len(WORDS) ** 2 == 65536
    assert all(word.isascii() and word.isalpha() and word.islower() for word in WORDS)
    for _ in range(50):
        first, second = code_words().split(" ")
        assert first in WORDS and second in WORDS
