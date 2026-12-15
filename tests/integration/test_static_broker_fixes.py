"""Static-token validation, policy preview and broker lifecycle fixes (plan §7.8, §10.6, §13.7)."""

from __future__ import annotations

from datetime import timedelta
import time
from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.mcpguard.approvals.broker import APPROVED, CLEAR_AFTER
from custom_components.mcpguard.const import CONF_PROFILES, DOMAIN
from custom_components.mcpguard.policy.presets import ensure_labels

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
    no_ask = await _ws_command(ws, {"type": f"{DOMAIN}/policy/preview", "profile": "no_ask"})
    assert no_ask["success"] is True
    control_entities = {eid for ids in no_ask["result"]["control"].values() for eid in ids}
    assert "switch.preview_switch" not in control_entities

    normal = await _ws_command(ws, {"type": f"{DOMAIN}/policy/preview", "profile": "claude_chat"})
    assert normal["success"] is True
    assert "switch.preview_switch" in normal["result"]["control"]["ask"]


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
