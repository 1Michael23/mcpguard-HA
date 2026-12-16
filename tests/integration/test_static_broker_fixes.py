"""Static-token validation, policy preview and broker lifecycle fixes (plan §7.8, §10.6, §13.7)."""

from __future__ import annotations

from datetime import timedelta
import time
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from homeassistant.components.persistent_notification.helpers import _async_get_or_create_notifications
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)
from homeassistant.util import dt as dt_util

from custom_components.mcpguard.approvals.broker import (
    APPROVED,
    BACKUP_AFTER,
    CANCELLED,
    CLEAR_AFTER,
    VOID,
    Broker,
)
from custom_components.mcpguard.const import CONF_PROFILES, DOMAIN, EVENT_RECEIVED
from custom_components.mcpguard.facts import FactsBuilder
from custom_components.mcpguard.policy.presets import (
    PRESET_LOOK,
    apply_assignments,
    ensure_labels,
    preset_assignments,
)

from ..conftest import Phone, tap


async def _ws_command(ws: Any, payload: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json_auto_id(payload)
    return await ws.receive_json()


async def test_static_token_requires_no_ask_profile(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    ws = await hass_ws_client(hass)
    rt = hass.data[DOMAIN]
    command = f"{DOMAIN}/tokens/create_static"

    rejected = await _ws_command(ws, {"type": command, "name": "Claude", "profile": "claude_chat"})
    assert rejected["success"] is False
    assert rejected["error"]["code"] == "ask_tier_not_allowed"
    assert "ask_tier" in rejected["error"]["message"]
    assert not any(c.kind == "static" for c in rt.store.connections.values())

    unknown = await _ws_command(ws, {"type": command, "name": "Bot", "profile": "missing"})
    assert unknown["success"] is False
    assert unknown["error"]["code"] == "invalid_profile"

    created = await _ws_command(ws, {"type": command, "name": "Log review", "profile": "log_agent"})
    assert created["success"] is True
    result = created["result"]
    assert result["token"].startswith("mcpg_st_")
    conn = rt.store.connections[result["connection_id"]]
    assert (conn.kind, conn.profile, conn.client_name) == ("static", "log_agent", "Log review")
    assert rt.store.authenticate(result["token"]) is conn

    changed = await _ws_command(
        ws,
        {
            "type": f"{DOMAIN}/connections/set_profile",
            "connection_id": conn.id,
            "profile": "claude_chat",
        },
    )
    assert changed["success"] is False
    assert changed["error"]["code"] == "ask_tier_not_allowed"
    assert rt.store.connections[conn.id].profile == "log_agent"


async def test_static_token_rejected_without_valid_policy(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    rt = hass.data[DOMAIN]
    rt.policy = None
    rt.policy_error = "broken options"
    ws = await hass_ws_client(hass)
    rejected = await _ws_command(ws, {"type": f"{DOMAIN}/tokens/create_static", "name": "Bot", "profile": "log_agent"})
    assert rejected["success"] is False
    assert rejected["error"]["code"] == "invalid_policy"
    assert "broken options" in rejected["error"]["message"]


async def test_policy_preview_hides_ask_without_ask_tier(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    labels = await ensure_labels(hass)
    reg = er.async_get(hass)
    entry = reg.async_get_or_create("switch", "test", "preview_switch", suggested_object_id="preview_switch")
    reg.async_update_entity(entry.entity_id, labels={labels["ai_ask"]})
    hass.states.async_set("switch.preview_switch", "off")

    opts = dict(guard.options)
    opts[CONF_PROFILES] = {
        **opts[CONF_PROFILES],
        "no_ask": {"control": {"ask": {"labels": [labels["ai_ask"]]}}, "ask_tier": False},
    }
    hass.config_entries.async_update_entry(guard, options=opts)
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)

    def control_of(result: dict[str, Any]) -> str:
        row = next(r for r in result["rows"] if r[0] == "switch.preview_switch")
        return str(row[result["columns"].index("control")])

    no_ask = await _ws_command(ws, {"type": f"{DOMAIN}/policy/entities", "profile": "no_ask"})
    assert no_ask["success"] is True
    assert control_of(no_ask["result"]) == "deny"

    normal = await _ws_command(ws, {"type": f"{DOMAIN}/policy/entities", "profile": "claude_chat"})
    assert normal["success"] is True
    assert control_of(normal["result"]) == "ask"


def _replaced(phone: Phone, prompt: Any, text: str) -> bool:
    tag = f"mcpguard-{prompt.id}"
    return any(payload.get("message") == text and payload.get("data", {}).get("tag") == tag for payload in phone.sent)


async def test_broker_lifecycle_texts(hass: HomeAssistant, guard: MockConfigEntry, phone: Phone) -> None:
    broker = hass.data[DOMAIN].broker

    phone.sent.clear()
    prompt = await broker.create("test", "Title", "Message", ttl=60)
    action = phone.last_action("APPROVE")
    phone.sent.clear()
    tap(hass, action, phone.user_id)
    await hass.async_block_till_done()
    assert prompt.state == APPROVED
    assert _replaced(phone, prompt, "Approved on Test Phone, done")

    phone.sent.clear()
    prompt = await broker.create("test", "Title", "Message", ttl=60)
    action = phone.last_action("REJECT")
    phone.sent.clear()
    tap(hass, action, phone.user_id)
    await hass.async_block_till_done()
    assert _replaced(phone, prompt, "Rejected")

    phone.sent.clear()
    prompt = await broker.create("test", "Title", "Message", ttl=60)
    phone.sent.clear()
    broker._expire(prompt.id)
    await hass.async_block_till_done()
    assert _replaced(phone, prompt, "Expired, nothing done")

    phone.sent.clear()
    prompt = await broker.create("proposal", "Title", "Message", ttl=60)
    phone.sent.clear()
    assert broker.cancel(prompt.id) is prompt
    await hass.async_block_till_done()
    assert _replaced(phone, prompt, "Cancelled by Claude")

    phone.sent.clear()
    prompt = await broker.create("test", "Title", "Message", ttl=60)
    phone.sent.clear()
    broker.decide_panel(prompt.id, True, phone.user_id)
    await hass.async_block_till_done()
    assert _replaced(phone, prompt, "Approved, done")


async def test_replay_rejected_after_prompt_pruned(hass: HomeAssistant, guard: MockConfigEntry, phone: Phone) -> None:
    rt = hass.data[DOMAIN]
    broker = rt.broker
    prompt = await broker.create("test", "Title", "Message", ttl=60)
    action = phone.last_action("APPROVE")
    broker.decide_panel(prompt.id, True, phone.user_id)
    await hass.async_block_till_done()
    assert prompt.nonce_hash in broker._used_nonces

    prompt.created_at = time.time() - 7200
    broker.prune(keep_seconds=3600)
    assert prompt.id not in broker.prompts
    assert prompt.nonce_hash not in broker._by_nonce
    assert prompt.nonce_hash not in broker._used_nonces

    before = sum(r.event == "approval_rejected_invalid" for r in rt.audit.records)
    tap(hass, action, phone.user_id)
    await hass.async_block_till_done()
    after = sum(r.event == "approval_rejected_invalid" for r in rt.audit.records)
    assert after == before + 1


async def test_clear_timers_cancelled_on_stop(hass: HomeAssistant, guard: MockConfigEntry, phone: Phone) -> None:
    broker = hass.data[DOMAIN].broker
    prompt = await broker.create("test", "Title", "Message", ttl=60)
    phone.sent.clear()
    broker.decide_panel(prompt.id, True, phone.user_id)
    await hass.async_block_till_done()
    assert len(broker._clear_timers) == 1
    assert len(phone.sent) == 1  # the replacement notification

    broker.async_stop()
    assert broker._clear_timers == set()

    await broker._replace(prompt, "Approved, done")
    assert len(phone.sent) == 1  # no replacement after stop

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=CLEAR_AFTER + 5))
    await hass.async_block_till_done()
    assert len(phone.sent) == 1  # no clear_notification after stop


# ---- facts: labels, visibility, stale data -------------------------------------------------


async def test_facts_labels_from_entity_device_parent_and_area(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    labels = await ensure_labels(hass)
    floor = fr.async_get(hass).async_create("Upper")
    area = ar.async_get(hass).async_create("Lab", floor_id=floor.floor_id, labels={labels["ai_read"]})
    dev_reg = dr.async_get(hass)
    parent = dev_reg.async_get_or_create(
        config_entry_id=guard.entry_id, identifiers={("test", "facts_parent")}, name="Parent"
    )
    parent = dev_reg.async_update_device(parent.id, labels={labels["ai_control"]})
    assert parent is not None
    child = dev_reg.async_get_or_create_child(
        config_entry_id=guard.entry_id,
        identifiers={("test", "facts_child")},
        parent_device_id=parent.id,
        name="Child",
    )
    dev_reg.async_update_child_device(child.id, area_id=area.id)
    reg = er.async_get(hass)
    entry = reg.async_get_or_create("light", "test", "facts_lamp", suggested_object_id="facts_lamp", device_id=child.id)
    reg.async_update_entity(entry.entity_id, labels={labels["ai_ask"]})
    hass.states.async_set(entry.entity_id, "on")

    facts = FactsBuilder(hass).facts(entry.entity_id)
    assert facts.labels == frozenset({labels["ai_ask"], labels["ai_control"], labels["ai_read"]})
    assert (facts.area_id, facts.floor_id) == (area.id, floor.floor_id)
    assert not facts.own

    # A label removed from the registry without the entity-registry cleanup event is stale.
    stale = lr.async_get(hass).async_create("Stale label")
    reg.async_update_entity(entry.entity_id, labels={*entry.labels, stale.label_id})
    del lr.async_get(hass).labels[stale.label_id]
    assert stale.label_id not in FactsBuilder(hass).facts(entry.entity_id).labels


async def test_facts_usable_and_own_entity_checks(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    labels = await ensure_labels(hass)
    reg = er.async_get(hass)
    fb = FactsBuilder(hass)

    hidden = reg.async_get_or_create("light", "test", "facts_hidden", suggested_object_id="facts_hidden")
    reg.async_update_entity(hidden.entity_id, hidden_by=er.RegistryEntryHider.USER, labels={labels["ai_read"]})
    hass.states.async_set(hidden.entity_id, "on")

    disabled = reg.async_get_or_create("light", "test", "facts_disabled", suggested_object_id="facts_disabled")
    reg.async_update_entity(disabled.entity_id, disabled_by=er.RegistryEntryDisabler.USER, labels={labels["ai_read"]})
    hass.states.async_set(disabled.entity_id, "on")

    own = reg.async_get_or_create("switch", DOMAIN, "facts_own", suggested_object_id="facts_own")
    reg.async_update_entity(own.entity_id, labels={labels["ai_read"], labels["ai_control"]})
    hass.states.async_set(own.entity_id, "on")

    assert not fb.usable(hidden.entity_id)
    assert not fb.usable(disabled.entity_id)
    assert fb.usable(own.entity_id)
    assert fb.facts(own.entity_id).own is True

    cover = reg.async_get_or_create("cover", "test", "facts_cover", suggested_object_id="facts_cover")
    hass.states.async_set(cover.entity_id, "closed", {"device_class": "garage"})
    assert fb.facts(cover.entity_id).device_class == "garage"


# ---- presets: apply-time safety -------------------------------------------------------------


async def test_presets_skip_ineligible_entities_and_stale_labels(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    labels = await ensure_labels(hass)
    reg = er.async_get(hass)
    entry = reg.async_get_or_create("light", "test", "preset_lamp", suggested_object_id="preset_lamp")
    assert apply_assignments(hass, {"ai_read": "missing_label"}, {entry.entity_id: "ai_read"}) == 0
    assert reg.async_get(entry.entity_id).labels == set()

    own = reg.async_get_or_create("switch", DOMAIN, "preset_own", suggested_object_id="preset_own")
    disabled = reg.async_get_or_create("light", "test", "preset_disabled", suggested_object_id="preset_disabled")
    reg.async_update_entity(disabled.entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    assignments = preset_assignments(hass, PRESET_LOOK)
    assert own.entity_id not in assignments
    assert disabled.entity_id not in assignments
    assert apply_assignments(hass, labels, {own.entity_id: "ai_read", disabled.entity_id: "ai_read"}) == 0
    assert reg.async_get(own.entity_id).labels == set()
    assert reg.async_get(disabled.entity_id).labels == set()


# ---- approval broker safeguards -------------------------------------------------------------


async def test_broker_payload_shape_and_nonce_uniqueness(
    hass: HomeAssistant, guard: MockConfigEntry, phone: Phone
) -> None:
    broker = hass.data[DOMAIN].broker
    phone.sent.clear()
    prompt = await broker.create(
        "connect",
        "Claude wants to connect",
        "Claude wants to connect. Code: acorn badger",
        ttl=60,
        details_uri="/mcpguard/connections",
    )
    payload = phone.sent[0]
    assert (payload["title"], payload["message"]) == (
        "Claude wants to connect",
        "Claude wants to connect. Code: acorn badger",
    )
    data = payload["data"]
    assert data["tag"] == f"mcpguard-{prompt.id}"
    assert data["group"] == "mcpguard"
    assert data["push"] == {"interruption-level": "time-sensitive"}
    assert (data["priority"], data["ttl"], data["channel"]) == ("high", 0, "MCP Guard approvals")
    # A plain tap opens the page where the request can still be answered.
    assert data["url"] == data["clickAction"] == "/mcpguard/connections"
    actions = data["actions"]
    assert len(actions) == 3
    assert actions[0]["action"].startswith("MCPGUARD_CONNECT_APPROVE_")
    assert actions[0]["authenticationRequired"] is True
    assert actions[1]["action"].startswith("MCPGUARD_CONNECT_REJECT_")
    assert actions[1]["destructive"] is True
    assert actions[2] == {"action": "URI", "title": "Details", "uri": "/mcpguard/connections"}
    nonce = actions[0]["action"].removeprefix("MCPGUARD_CONNECT_APPROVE_")
    assert len(nonce) == 26 and nonce.isalnum() and nonce.isupper()
    assert nonce not in prompt.public().values()

    phone.sent.clear()
    second = await broker.create("test", "Title", "Message", ttl=60)
    assert second.nonce_hash != prompt.nonce_hash
    assert phone.last_action("APPROVE").startswith("MCPGUARD_APPROVE_")


async def test_broker_receipts_require_approver_and_suppress_backup(
    hass: HomeAssistant, guard: MockConfigEntry, phone: Phone, hass_read_only_user: Any
) -> None:
    broker = hass.data[DOMAIN].broker
    prompt = await broker.create("test", "Title", "Message", ttl=120)
    tag = f"mcpguard-{prompt.id}"

    # Receipts from a non-approver or without a user context are ignored.
    hass.bus.async_fire(EVENT_RECEIVED, {"tag": tag}, context=Context(user_id=hass_read_only_user.id))
    hass.bus.async_fire(EVENT_RECEIVED, {"data": {"tag": tag}}, context=Context(user_id=None))
    await hass.async_block_till_done()
    assert prompt.delivered_to == []

    # An approver receipt is recorded and prevents the backup persistent notification.
    hass.bus.async_fire(EVENT_RECEIVED, {"data": {"tag": tag}}, context=Context(user_id=phone.user_id))
    await hass.async_block_till_done()
    assert prompt.delivered_to == ["Test Phone"]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=BACKUP_AFTER + 1))
    await hass.async_block_till_done()
    notifications = _async_get_or_create_notifications(hass)
    assert f"{DOMAIN}_{prompt.id}" not in notifications

    # Without a receipt, the backup persistent notification appears after 30 s and is dismissed on decision.
    prompt2 = await broker.create("test", "Title", "Message", ttl=120)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=BACKUP_AFTER + 1))
    await hass.async_block_till_done()
    assert f"{DOMAIN}_{prompt2.id}" in _async_get_or_create_notifications(hass)
    broker.cancel(prompt2.id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}_{prompt2.id}" not in _async_get_or_create_notifications(hass)


async def test_broker_cancel_and_expire_consume_nonce_and_reject_replay(
    hass: HomeAssistant, guard: MockConfigEntry, phone: Phone
) -> None:
    rt = hass.data[DOMAIN]
    broker = rt.broker
    prompt = await broker.create("proposal", "Title", "Message", ttl=60)
    action = phone.last_action("APPROVE")
    assert prompt.nonce_hash not in broker._used_nonces
    assert broker.cancel(prompt.id) is prompt
    await hass.async_block_till_done()
    assert prompt.state == CANCELLED
    assert prompt.nonce_hash in broker._used_nonces

    before = sum(r.event == "approval_rejected_invalid" for r in rt.audit.records)
    tap(hass, action, phone.user_id)
    await hass.async_block_till_done()
    assert prompt.state == CANCELLED
    assert sum(r.event == "approval_rejected_invalid" for r in rt.audit.records) == before + 1

    prompt2 = await broker.create("proposal", "Title", "Message", ttl=60)
    expired_action = phone.last_action("REJECT")
    broker._expire(prompt2.id)
    await hass.async_block_till_done()
    assert prompt2.nonce_hash in broker._used_nonces
    tap(hass, expired_action, phone.user_id)
    await hass.async_block_till_done()
    assert prompt2.state == "expired"


async def test_broker_panel_permissions_and_stopped_state(
    hass: HomeAssistant, guard: MockConfigEntry, phone: Phone
) -> None:
    rt = hass.data[DOMAIN]
    broker = rt.broker
    prompt = await broker.create("proposal", "Title", "Message", ttl=60)
    assert broker.decide_panel(prompt.id, True, "unconfigured-admin") is None
    assert prompt.state == "pending"
    assert any(r.event == "approval_rejected_invalid" and r.detail.get("via") == "panel" for r in rt.audit.records)

    broker.panel_user_ids.add("panel-admin")
    assert broker.decide_panel(prompt.id, True, "panel-admin") is prompt
    await hass.async_block_till_done()
    assert (prompt.state, prompt.decided_by, prompt.decided_via) == (APPROVED, "panel-admin", "panel")

    prompt2 = await broker.create("proposal", "Title", "Message", ttl=60)
    broker.async_stop()
    assert broker.decide_panel(prompt2.id, True, phone.user_id) is None
    assert broker.cancel(prompt2.id) is None
    assert prompt2.state == "pending"
    with pytest.raises(RuntimeError):
        await broker.create("test", "Title", "Message", ttl=60)


async def test_broker_malformed_approver_entry_has_no_approver_user(hass: HomeAssistant) -> None:
    bad = MockConfigEntry(
        domain="mobile_app",
        title="Bad Phone",
        data={"device_name": "Bad Phone", "user_id": None, "os_name": "iOS"},
    )
    bad.add_to_hass(hass)
    broker = Broker(hass, None, approver_entry_ids=[bad.entry_id])
    assert broker.approvers() == []
    assert broker.approver_user_ids() == set()
    assert "None" not in broker.approver_user_ids()

    nameless = MockConfigEntry(
        domain="mobile_app",
        title="Nameless Phone",
        data={"device_name": "", "user_id": "some-user", "os_name": "iOS"},
    )
    nameless.add_to_hass(hass)
    broker2 = Broker(hass, None, approver_entry_ids=[nameless.entry_id])
    assert broker2.approvers() == []


async def test_broker_void_text_clear_timer_and_unload_cleanup(
    hass: HomeAssistant, guard: MockConfigEntry, phone: Phone
) -> None:
    rt = hass.data[DOMAIN]
    broker = rt.broker
    prompt = await broker.create("proposal", "Title", "Message", ttl=60)
    phone.sent.clear()
    broker._decide(prompt, VOID, user_id=None, via="reresolve", device=None)
    await hass.async_block_till_done()
    assert _replaced(phone, prompt, "Changed before running, nothing done")

    prompt2 = await broker.create("test", "Title", "Message", ttl=60)
    phone.sent.clear()
    broker.decide_panel(prompt2.id, True, phone.user_id)
    await hass.async_block_till_done()
    assert len(phone.sent) == 1
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=CLEAR_AFTER + 1))
    await hass.async_block_till_done()
    assert any(
        payload.get("message") == "clear_notification"
        and payload.get("data", {}).get("tag") == f"mcpguard-{prompt2.id}"
        for payload in phone.sent
    )

    pending = await broker.create("test", "Title", "Message", ttl=120)
    assert len(pending._timers) == 2
    phone.sent.clear()
    await hass.config_entries.async_unload(guard.entry_id)
    await hass.async_block_till_done()
    assert pending._timers == []
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=200))
    await hass.async_block_till_done()
    assert phone.sent == []
