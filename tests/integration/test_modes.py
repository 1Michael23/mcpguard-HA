"""Access modes, unlock prompts and AI anytime (plan §10.8) beyond the bypass cases."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.components.homeassistant.exposed_entities import async_should_expose
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er, label_registry as lr
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.mcpguard import access
from custom_components.mcpguard.const import CONF_APPROVALS, CONF_LABELS, DOMAIN, LABEL_ANYTIME, TEXT

from ..conftest import Phone, call, connect, tap

pytestmark = pytest.mark.usefixtures("cimd")

MODE = "select.mcpguard_mode"


def _entity(hass: HomeAssistant, eid: str, state: str, labels: set[str]) -> None:
    domain, object_id = eid.split(".")
    reg = er.async_get(hass)
    reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    reg.async_update_entity(eid, labels=labels)
    hass.states.async_set(eid, state)


async def _mode(hass: HomeAssistant, option: str, context: Context | None = None) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": MODE, "option": option}, blocking=True, context=context
    )
    await hass.async_block_till_done()


async def _ws(ws: Any, payload: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json_auto_id(payload)
    return dict(await ws.receive_json())


def _prompts(phone: Phone) -> list[dict[str, Any]]:
    return [p for p in phone.sent if "wants to use" in str(p.get("title")) and "actions" in p.get("data", {})]


@pytest.fixture
async def token(hass: HomeAssistant, guard: MockConfigEntry, client: Any, phone: Phone) -> str:
    _entity(hass, "light.desk", "on", {"ai_control"})
    _entity(hass, "sensor.pump_power", "12", {"ai_read", "ai_anytime"})
    return str((await connect(hass, client, phone))["access_token"])


def _rt(hass: HomeAssistant) -> Any:
    return hass.data[DOMAIN]


async def test_new_installs_start_locked_and_changes_are_audited(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    changes = [r for r in _rt(hass).audit.records if r.event == "mode_changed"]
    # The conftest switched a fresh entry from its default (Locked) to Open.
    assert [(r.detail["from"], r.detail["to"], r.detail["source"]) for r in changes] == [("locked", "open", "entity")]
    assert hass.states.get(MODE).state == "open"
    assert hass.states.get(MODE).attributes["options"] == ["open", "locked", "quiet"]


async def test_mode_survives_a_reload(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    await _mode(hass, "quiet")
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    assert _rt(hass).mode == "quiet"
    assert hass.states.get(MODE).state == "quiet"


async def test_a_scene_sets_the_mode(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    assert await async_setup_component(hass, "scene", {"scene": [{"name": "Goodnight", "entities": {MODE: "quiet"}}]})
    await hass.async_block_till_done()
    await hass.services.async_call("scene", "turn_on", {"entity_id": "scene.goodnight"}, blocking=True)
    await hass.async_block_till_done()
    assert _rt(hass).mode == "quiet"


async def test_only_admins_and_automations_can_open(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    await _mode(hass, "locked")
    member = await hass.auth.async_create_user("Household member", group_ids=[GROUP_ID_USER])
    with pytest.raises(ServiceValidationError):
        await _mode(hass, "open", Context(user_id=member.id))
    assert _rt(hass).mode == "locked"
    await _mode(hass, "quiet", Context(user_id=member.id))  # stricter is always fine
    assert _rt(hass).mode == "quiet"
    await _mode(hass, "open")  # an automation (no user)
    assert _rt(hass).mode == "open"


async def test_quiet_hours_switch_the_mode_at_start_and_end(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    # Minutes ahead only: jumping hours would also fire HA's own timers (HTTP config revert).
    base = dt_util.now().replace(second=0, microsecond=0)
    at = [base + timedelta(minutes=i) for i in range(5)]

    async def quiet_hours(start: Any, end: Any) -> None:
        options = dict(guard.options)
        window = {"start": start.strftime("%H:%M"), "end": end.strftime("%H:%M")}
        options[CONF_APPROVALS] = {**options[CONF_APPROVALS], "quiet_hours": window}
        hass.config_entries.async_update_entry(guard, options=options)
        await hass.async_block_till_done()

    async def tick(when: Any) -> None:
        async_fire_time_changed(hass, when)
        await hass.async_block_till_done()

    await quiet_hours(at[1], at[2])
    await _mode(hass, "locked")
    await tick(at[1])
    assert _rt(hass).mode == "quiet"
    await tick(at[2])
    assert _rt(hass).mode == "locked"
    # The end only leaves Quiet: an owner who opened MCP Guard during quiet hours keeps it open.
    await quiet_hours(at[3], at[4])
    await tick(at[3])
    assert _rt(hass).mode == "quiet"
    await _mode(hass, "open")
    await tick(at[4])
    assert _rt(hass).mode == "open"
    sources = [r.detail["source"] for r in _rt(hass).audit.records if r.event == "mode_changed"]
    assert sources.count("quiet_hours") == 3


async def test_unlock_round_trip_expiry_and_cooldown(
    hass: HomeAssistant, client: Any, token: str, phone: Phone
) -> None:
    rt = _rt(hass)
    await _mode(hass, "locked")
    pump = await call(client, token, "get_state", {"entity_ids": ["sensor.pump_power"]})
    assert [s["entity_id"] for s in pump["structuredContent"]["states"]] == ["sensor.pump_power"]
    await hass.async_block_till_done()
    assert _prompts(phone) == []  # the lock hid nothing: no prompt
    await call(client, token, "get_state", {"entity_ids": ["light.desk"]})
    await hass.async_block_till_done()
    (prompt,) = _prompts(phone)
    titles = [a["title"] for a in prompt["data"]["actions"]]
    assert titles[:2] == ["Unlock 2h", "Not now"]
    assert prompt["data"]["push"]["interruption-level"] == "time-sensitive"

    tap(hass, phone.last_action("REJECT"), phone.user_id)  # "Not now"
    await hass.async_block_till_done()
    await call(client, token, "get_state", {"entity_ids": ["light.desk"]})
    await hass.async_block_till_done()
    assert len(_prompts(phone)) == 1  # cooling down
    rt.unlock_cooldown.clear()
    await call(client, token, "get_state", {"entity_ids": ["light.desk"]})
    await hass.async_block_till_done()
    assert len(_prompts(phone)) == 2

    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    who = (await call(client, token, "whoami"))["structuredContent"]
    assert who["access"]["mode"] == "locked" and who["access"]["locked"] is False
    assert who["access"]["unlocked_until"] is not None and "locked" not in who
    (conn_id,) = rt.unlocked
    events = [r for r in rt.audit.records if r.event == "unlocked"]
    assert events[-1].detail == {"via": "phone", "hours": 2} and events[-1].approver == phone.user_id
    assert events[-1].client == rt.store.connections[conn_id].client_name  # reads on its own in Activity

    rt.unlocked[conn_id] = 0.0  # the window ran out
    again = (await call(client, token, "get_state", {"entity_ids": ["light.desk"]}))["structuredContent"]
    assert again["states"] == [] and again["locked"] is True


async def test_every_locked_answer_carries_the_same_notice(
    hass: HomeAssistant, client: Any, token: str, phone: Phone
) -> None:
    await _mode(hass, "locked")
    for name, args in (
        ("whoami", {}),
        ("list_entities", {}),
        ("get_state", {"entity_ids": ["sensor.pump_power"]}),
        ("get_state", {"entity_ids": ["light.desk"]}),
    ):
        got = await call(client, token, name, args)
        assert got["structuredContent"]["notice"] == TEXT["locked"], name
        assert got["content"][-1]["text"] == TEXT["locked"]
    who = (await call(client, token, "whoami"))["structuredContent"]
    assert who["read"]["entities"] == 1 and who["access"]["locked"] is True
    await _mode(hass, "quiet")
    quiet = (await call(client, token, "get_state", {"entity_ids": ["sensor.pump_power"]}))["structuredContent"]
    assert quiet["notice"] == TEXT["quiet"] and quiet["states"]
    records = [r for r in _rt(hass).audit.records if r.tool == "get_state"]
    assert records[-1].detail == {"locked": True}
    assert any(r.detail.get("lock_blocked") for r in records)


async def test_entering_quiet_withdraws_open_prompts(
    hass: HomeAssistant, client: Any, token: str, phone: Phone
) -> None:
    await _mode(hass, "locked")
    await call(client, token, "get_state", {"entity_ids": ["light.desk"]})
    await hass.async_block_till_done()
    action = phone.last_action("APPROVE")
    await _mode(hass, "quiet")
    assert any(p.get("message") == "No longer needed" for p in phone.sent)
    await _mode(hass, "locked")
    tap(hass, action, phone.user_id)
    await hass.async_block_till_done()
    assert _rt(hass).unlocked == {}


async def test_static_tokens_never_prompt(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any, phone: Phone, hass_ws_client: Any
) -> None:
    _entity(hass, "sensor.tank", "3", {"ai_read"})
    ws = await hass_ws_client(hass)
    created = await _ws(ws, {"type": f"{DOMAIN}/tokens/create_static", "name": "Bot", "profile": "log_agent"})
    static = created["result"]["token"]
    await _mode(hass, "locked")
    got = await call(client, static, "get_state", {"entity_ids": ["sensor.tank"]})
    assert got["structuredContent"]["states"] == []
    await hass.async_block_till_done()
    assert _prompts(phone) == []
    # The panel can still unlock it.
    unlocked = await _ws(
        ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": created["result"]["connection_id"]}
    )
    assert unlocked["success"] is True and unlocked["result"]["unlocked_until"]
    assert (await call(client, static, "get_state", {"entity_ids": ["sensor.tank"]}))["structuredContent"]["states"]


async def test_panel_unlock_lock_and_connection_list(
    hass: HomeAssistant, client: Any, token: str, phone: Phone, hass_ws_client: Any
) -> None:
    rt = _rt(hass)
    ws = await hass_ws_client(hass)
    await _mode(hass, "locked")
    await call(client, token, "get_state", {"entity_ids": ["light.desk"]})
    await hass.async_block_till_done()
    (conn,) = (await _ws(ws, {"type": f"{DOMAIN}/connections/list"}))["result"]["connections"]
    assert conn["locked"] is True and conn["unlocked_until"] is None
    prompt_id = rt.unlock_prompts[conn["id"]]
    got = await _ws(ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": conn["id"]})
    assert got["success"] is True
    assert rt.broker.prompts[prompt_id].state == "approved"  # the open prompt was answered too
    (conn,) = (await _ws(ws, {"type": f"{DOMAIN}/connections/list"}))["result"]["connections"]
    assert conn["locked"] is False and conn["unlocked_until"] > dt_util.utcnow().timestamp()
    locked = await _ws(ws, {"type": f"{DOMAIN}/connections/lock"})
    assert locked["result"] == {"locked": 1}
    await _mode(hass, "quiet")
    refused = await _ws(ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": conn["id"], "hours": 1})
    assert refused["success"] is False and refused["error"]["code"] == "quiet"
    status = (await _ws(ws, {"type": f"{DOMAIN}/status"}))["result"]
    assert (status["mode"], status["mode_entity"]) == ("quiet", MODE)


async def test_anytime_labelling_and_entity_column(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    _entity(hass, "light.desk", "on", {"ai_control"})
    ws = await hass_ws_client(hass)
    applied = await _ws(ws, {"type": f"{DOMAIN}/labels/apply", "entity_ids": ["light.desk"], "anytime": True})
    assert applied["result"] == {"changed": 1, "skipped": 0}
    assert er.async_get(hass).async_get("light.desk").labels == {"ai_control", "ai_anytime"}
    rows = (await _ws(ws, {"type": f"{DOMAIN}/policy/entities", "profile": "claude_chat"}))["result"]
    columns = rows["columns"]
    desk = next(dict(zip(columns, r, strict=True)) for r in rows["rows"] if r[0] == "light.desk")
    assert desk["anytime"] is True and desk["ai"] == ["ai_control"]
    # A role change keeps AI anytime; removing anytime keeps the role.
    await _ws(ws, {"type": f"{DOMAIN}/labels/apply", "entity_ids": ["light.desk"], "role": "ai_read"})
    assert er.async_get(hass).async_get("light.desk").labels == {"ai_read", "ai_anytime"}
    await _ws(ws, {"type": f"{DOMAIN}/labels/apply", "entity_ids": ["light.desk"], "anytime": False})
    assert er.async_get(hass).async_get("light.desk").labels == {"ai_read"}
    empty = await _ws(ws, {"type": f"{DOMAIN}/labels/apply", "entity_ids": ["light.desk"]})
    assert empty["success"] is False


async def test_existing_entries_gain_the_anytime_label(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    labels = {k: v for k, v in guard.options[CONF_LABELS].items() if k != LABEL_ANYTIME}
    hass.config_entries.async_update_entry(guard, options={**guard.options, CONF_LABELS: labels})
    await hass.async_block_till_done()
    assert guard.options[CONF_LABELS][LABEL_ANYTIME] == "ai_anytime"
    assert lr.async_get(hass).async_get_label("ai_anytime") is not None
    assert _rt(hass).policy.anytime_labels == frozenset({"ai_anytime"})


async def test_own_entities_are_hidden_from_voice_assistants(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    for entity_id in (MODE, "switch.mcpguard_enabled"):
        for assistant in ("conversation", "cloud.alexa", "cloud.google_assistant"):
            assert async_should_expose(hass, assistant, entity_id) is False, (entity_id, assistant)


async def _static(ws: Any, name: str) -> dict[str, Any]:
    created = await _ws(ws, {"type": f"{DOMAIN}/tokens/create_static", "name": name, "profile": "log_agent"})
    return dict(created["result"])


async def _save(hass: HomeAssistant, ws: Any, per_call: int) -> None:
    policy = (await _ws(ws, {"type": f"{DOMAIN}/policy/get"}))["result"]["policy"]
    policy["limits"] = {**policy.get("limits", {}), "entities_per_call": per_call}
    saved = await _ws(ws, {"type": f"{DOMAIN}/policy/save", "policy": policy})
    assert saved["success"] is True and saved["result"]["saved"] is True
    await hass.async_block_till_done()


async def test_a_policy_save_keeps_unlocks_with_their_end_times(
    hass: HomeAssistant, guard: MockConfigEntry, client: Any, hass_ws_client: Any
) -> None:
    _entity(hass, "sensor.tank", "3", {"ai_read"})
    ws = await hass_ws_client(hass)
    kept, gone, cooled = await _static(ws, "Kept"), await _static(ws, "Gone"), await _static(ws, "Cooled")
    await _mode(hass, "locked")
    old = _rt(hass)
    for conn in (kept, gone):
        await _ws(ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": conn["connection_id"], "hours": 1})
    end = old.unlocked[kept["connection_id"]]
    old.unlock_cooldown[cooled["connection_id"]] = end
    await _ws(ws, {"type": f"{DOMAIN}/connections/revoke", "connection_id": gone["connection_id"]})

    await _save(hass, ws, 7)
    rt = _rt(hass)
    assert rt is not old and rt.policy.limits.entities_per_call == 7
    assert rt.unlocked == {kept["connection_id"]: end}  # same end: no window grows; revoked dropped
    assert rt.unlock_cooldown == {cooled["connection_id"]: end}
    (rec,) = [r for r in rt.audit.records if r.event == "unlocks_kept"]
    assert rec.detail == {"via": "policy_save", "connection_ids": [kept["connection_id"]]}
    got = await call(client, kept["token"], "get_state", {"entity_ids": ["sensor.tank"]})
    assert got["structuredContent"]["states"] and "locked" not in got["structuredContent"]


async def test_only_a_fresh_policy_save_carries_unlocks(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    ws = await hass_ws_client(hass)
    conn = await _static(ws, "Bot")
    cid = conn["connection_id"]
    await _mode(hass, "locked")
    await _ws(ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": cid})

    # An unchanged save starts no reload and leaves nothing for a later one.
    policy = (await _ws(ws, {"type": f"{DOMAIN}/policy/get"}))["result"]["policy"]
    await _ws(ws, {"type": f"{DOMAIN}/policy/save", "policy": policy})
    assert access.KEPT_UNLOCKS not in hass.data and cid in _rt(hass).unlocked

    # Any other reload (integrations page, options flow) re-locks.
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    assert _rt(hass).unlocked == {}

    # A stash too old to belong to this reload is ignored.
    await _ws(ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": cid})
    access.stash_unlocks(_rt(hass))
    hass.data[access.KEPT_UNLOCKS]["at"] -= access.KEPT_TTL + 1
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    assert _rt(hass).unlocked == {} and access.KEPT_UNLOCKS not in hass.data

    # Quiet when the save's reload finishes: nothing comes back.
    await _ws(ws, {"type": f"{DOMAIN}/connections/unlock", "connection_id": cid})
    access.stash_unlocks(_rt(hass))
    await _mode(hass, "quiet")
    await hass.config_entries.async_reload(guard.entry_id)
    await hass.async_block_till_done()
    assert _rt(hass).mode == "quiet" and _rt(hass).unlocked == {}
