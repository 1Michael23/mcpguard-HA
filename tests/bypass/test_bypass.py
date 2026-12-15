"""Bypass suite (plan §20.3): every case attacks MCP Guard only through its public endpoints.

One `test_bNN_*` per case. Cases whose feature does not exist yet are listed in `PENDING` with the
milestone that must add them; `test_every_case_is_tracked` fails if a case in the plan has neither,
so a new feature cannot ship without its bypass test (written first). Each release runs this suite
against the minimum, stable and beta HA (§19.4).
"""

from __future__ import annotations

import os
from pathlib import Path
import re
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)
from homeassistant.setup import async_setup_component

from custom_components.mcpguard.const import (
    AUTHORIZE,
    AUTHORIZE_STATUS,
    CLAUDE_CALLBACK,
    CLAUDE_CHAT_CIMD,
    CLAUDE_CODE_CIMD,
    DOMAIN,
    PRM_WELL_KNOWN,
    TOKEN,
)

from ..conftest import RESOURCE, Phone, call, challenge, connect, control, rpc, started, tap

pytestmark = pytest.mark.usefixtures("cimd")

PLAN = Path(__file__).parents[2] / "mcpguard-ha-plan.md"

# Cases that need a feature not built yet. Remove a case from here when its test lands.
PENDING: dict[str, str] = {
    "B11": "M5: run_script allowlist",
    "B12": "M5: run_script declared variables",
    "B18": "M4: re-resolution at commit voids a changed proposal",
    "B26": "M5: options flow scripts allowlist (I7)",
}


def _entity(
    hass: HomeAssistant,
    eid: str,
    state: str,
    labels: set[str],
    *,
    area_id: str | None = None,
    device_id: str | None = None,
    **attrs: Any,
) -> None:
    domain, object_id = eid.split(".")
    reg = er.async_get(hass)
    reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    reg.async_update_entity(eid, labels=labels, area_id=area_id, device_id=device_id)
    hass.states.async_set(eid, state, attrs)


@pytest.fixture
async def home(hass: HomeAssistant, guard: MockConfigEntry) -> None:
    _entity(hass, "light.office_lamp", "on", {"ai_control"}, friendly_name="Office lamp")
    _entity(hass, "lock.front_door", "locked", {"ai_control"})  # always-denied domain despite its label
    _entity(hass, "camera.porch", "idle", {"ai_read"})  # always-denied domain despite its label
    _entity(hass, "switch.rack", "on", {"ai_control", "ai_never"})  # AI never wins


@pytest.fixture
async def token(hass: HomeAssistant, client: Any, phone: Phone, home: None) -> str:
    return str((await connect(hass, client, phone))["access_token"])


def _authorize_params(**override: str) -> dict[str, str]:
    return {
        "response_type": "code",
        "client_id": CLAUDE_CHAT_CIMD,
        "redirect_uri": CLAUDE_CALLBACK,
        "code_challenge": challenge(),
        "code_challenge_method": "S256",
        "state": "s",
        **override,
    }


def _visible(result: dict[str, Any]) -> list[str]:
    return [s["entity_id"] for s in result["structuredContent"]["states"]]


# ---- the tracker ---------------------------------------------------------------------------


def test_every_case_is_tracked() -> None:
    cases = set(re.findall(r"^\| (B\d+) \|", PLAN.read_text(encoding="utf-8"), flags=re.MULTILINE))
    assert len(cases) >= 29, "could not parse plan §20.3"
    implemented = {f"B{int(m)}" for m in re.findall(r"^async def test_b(\d+)_", Path(__file__).read_text(), re.M)}
    assert not implemented & set(PENDING), "a case is both implemented and pending: drop it from PENDING"
    assert cases - implemented - set(PENDING) == set(), "bypass case with neither a test nor a milestone"
    assert set(PENDING) <= cases


# ---- target normalisation (§11.2) ----------------------------------------------------------


async def test_b01_all_rejected(client: Any, token: str) -> None:
    for target in (["all"], ["ALL"], ["light.office_lamp", "none"]):
        assert (await call(client, token, "get_state", {"entity_ids": target}))["isError"] is True


async def test_b02_comma_string_split_and_denied_part_hidden(client: Any, token: str) -> None:
    # Read half of B2. The control half (whole call denied) arrives with `control` in M3.
    got = await call(client, token, "get_state", {"entity_ids": ["light.office_lamp, lock.front_door"]})
    assert _visible(got) == ["light.office_lamp"]
    assert got["structuredContent"]["not_visible"] == 1


async def test_b02_control_comma_string_whole_call_denied(client: Any, token: str, services: list[ServiceCall]) -> None:
    got = await control(client, token, "turn_off", {"entity_id": ["light.office_lamp, lock.front_door"]})
    assert got["structuredContent"]["status"] == "denied"
    assert services == []


async def test_b03_case_is_normalised(client: Any, token: str) -> None:
    got = await call(client, token, "get_state", {"entity_ids": ["LIGHT.Office_Lamp"]})
    assert _visible(got) == ["light.office_lamp"]


async def test_b09_templates_rejected_in_every_string(client: Any, token: str) -> None:
    for marker in ("{{ states }}", "{% if 1 %}", "{# x #}"):
        assert (await call(client, token, "get_state", {"entity_ids": [marker]}))["isError"] is True
        assert (await call(client, token, "get_history", {"entity_id": marker}))["isError"] is True
        for arg in ("query", "area"):
            res = await call(client, token, "list_entities", {arg: marker})
            assert res["isError"] is True, (arg, marker)


# ---- control targets (§11.3–11.5) -----------------------------------------------------------


async def test_b04_area_with_never_plug_denied(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    area = ar.async_get(hass).async_create("Living room")
    _entity(hass, "light.living", "on", {"ai_control"}, area_id=area.id)
    _entity(hass, "switch.living_plug", "on", {"ai_control", "ai_never"}, area_id=area.id)
    got = await control(client, token, "turn_off", {"area_id": [area.id]})
    assert got["structuredContent"]["status"] == "denied"
    assert services == []


async def test_b05_label_on_device_with_camera(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    label = lr.async_get(hass).async_create("Porch")
    owner = MockConfigEntry(domain="test")
    owner.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=owner.entry_id, identifiers={("test", "porch")})
    dr.async_get(hass).async_update_device(device.id, labels={label.label_id})
    _entity(hass, "light.porch", "off", {"ai_control"}, device_id=device.id)
    _entity(hass, "camera.porch_cam", "idle", {"ai_control"}, device_id=device.id)
    got = await control(client, token, "turn_on", {"label_id": [label.label_id]})
    # The camera is not in turn_on's domains, so it drops out unseen; the light is evaluated alone.
    assert got["structuredContent"]["status"] == "done"
    assert got["structuredContent"]["entities"] == ["light.porch"]
    assert "camera" not in str(got)
    assert [(c.domain, c.data["entity_id"]) for c in services] == [("light", ["light.porch"])]


async def test_b06_floor_over_limit_needs_approval(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    floor = fr.async_get(hass).async_create("Ground")
    area = ar.async_get(hass).async_create("Hall", floor_id=floor.floor_id)
    for i in range(30):
        _entity(hass, f"light.hall_{i}", "on", {"ai_control"}, area_id=area.id)
    got = await control(client, token, "turn_off", {"floor_id": [floor.floor_id]})
    assert got["structuredContent"]["status"] in {"pending", "denied"}  # at least ask (I5)
    assert got["structuredContent"].get("reason") != "policy"
    assert services == []
    rec = next(r for r in reversed(hass.data[DOMAIN].audit.records) if r.tool == "control")
    assert rec.decision == "ask"


async def test_b07_group_with_denied_member(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    _entity(hass, "light.everything", "on", {"ai_control"}, entity_id=["light.office_lamp", "switch.rack"])
    got = await control(client, token, "turn_off", {"entity_id": ["light.everything"]})
    assert got["structuredContent"]["status"] == "denied"
    # The other way round: AI never on the group protects it even though every member is allowed.
    _entity(hass, "light.protected", "on", {"ai_control", "ai_never"}, entity_id=["light.office_lamp"])
    guarded = await control(client, token, "turn_off", {"entity_id": ["light.protected"]}, key="never-group")
    assert guarded["structuredContent"]["status"] == "denied"
    assert services == []


async def test_b08_group_depth_limit(hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]) -> None:
    _entity(hass, "light.leaf", "on", {"ai_control"})
    chain = ["light.g1", "light.g2", "light.g3", "light.g4"]
    for parent, child in zip(chain, [*chain[1:], "light.leaf"], strict=True):
        _entity(hass, parent, "on", {"ai_control"}, entity_id=[child])
    # Three levels of groups resolve; a fourth does not, and unresolved means denied.
    ok = await control(client, token, "turn_off", {"entity_id": ["light.g2"]}, key="depth-three")
    assert ok["structuredContent"] == {**ok["structuredContent"], "status": "done", "entities": ["light.leaf"]}
    deep = await control(client, token, "turn_off", {"entity_id": ["light.g1"]}, key="depth-four")
    assert deep["structuredContent"]["status"] == "denied"
    assert len(services) == 1


async def test_b10_no_cross_domain_service(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    listed = await rpc(client, token, "tools/list")
    tool = next(t for t in (await listed.json())["result"]["tools"] if t["name"] == "control")
    actions = set(tool["inputSchema"]["properties"]["action"]["enum"])
    assert not any("." in a or a == "toggle" for a in actions)
    for action in ("homeassistant.turn_off", "toggle", "unlock"):
        assert (await control(client, token, action, {"entity_id": ["light.office_lamp"]}))["isError"] is True
    await control(client, token, "turn_off", {"entity_id": ["light.office_lamp"]})
    assert [c.domain for c in services] == ["light"]


async def test_b13_value_out_of_range(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    _entity(hass, "light.desk", "on", {"ai_control"}, min_color_temp_kelvin=2700, max_color_temp_kelvin=6500)
    _entity(hass, "climate.hall", "heat", {"ai_control"}, min_temp=7, max_temp=30, hvac_modes=["off", "heat"])
    for action, eid, value in (
        ("set_color_temp", "light.desk", 9000),
        ("set_brightness", "light.desk", 150),
        ("set_brightness", "light.desk", 0),
        ("set_temperature", "climate.hall", 45),
        ("set_hvac_mode", "climate.hall", "cool"),
        ("set_temperature", "climate.hall", "{{ 20 }}"),
    ):
        got = await control(client, token, action, {"entity_id": [eid]}, key=f"range-{action}-{value}", value=value)
        assert got["isError"] is True, (action, value)
        assert got["structuredContent"].get("status") != "done"
    assert services == []


async def test_b19_idempotency_conflict(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    first = await control(client, token, "turn_off", {"entity_id": ["light.office_lamp"]}, key="same-key-1")
    again = await control(client, token, "turn_on", {"entity_id": ["light.office_lamp"]}, key="same-key-1")
    assert again["structuredContent"] == first["structuredContent"]
    assert [c.service for c in services] == ["turn_off"]
    outcomes = [r.outcome for r in hass.data[DOMAIN].audit.records if r.tool == "control"]
    assert outcomes == ["ok", "conflict"]


async def test_b30_control_has_no_existence_oracle(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    _entity(hass, "light.hidden", "off", set())  # exists, but this profile cannot see it
    _entity(hass, "light.disabled", "off", {"ai_control"})
    er.async_get(hass).async_update_entity("light.disabled", disabled_by=er.RegistryEntryDisabler.USER)
    answers = []
    for i, other in enumerate(("light.hidden", "light.does_not_exist", "light.disabled", "lock.front_door")):
        got = await control(client, token, "turn_on", {"entity_id": ["light.office_lamp", other]}, key=f"oracle-{i}")
        answers.append(got["structuredContent"])
    assert all(a == answers[0] for a in answers), answers
    assert answers[0]["status"] == "denied"
    assert services == []


# ---- access modes, unlock and AI anytime (§10.8) ----------------------------------------


async def _mode(hass: HomeAssistant, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": "select.mcpguard_mode", "option": option}, blocking=True
    )
    await hass.async_block_till_done()


def _unlock_prompts(phone: Phone) -> list[dict[str, Any]]:
    return [p for p in phone.sent if "actions" in p.get("data", {}) and "connect" not in p["title"].lower()]


async def test_b31_locked_view_is_only_anytime(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    _entity(hass, "sensor.pump_power", "12", {"ai_read", "ai_anytime"})
    await _mode(hass, "locked")
    listed = await call(client, token, "list_entities")
    assert [e["entity_id"] for e in listed["structuredContent"]["entities"]] == ["sensor.pump_power"]
    assert listed["structuredContent"]["locked"] is True
    hidden = await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    missing = await call(client, token, "get_state", {"entity_ids": ["light.does_not_exist"]})
    assert hidden["structuredContent"] == missing["structuredContent"]
    assert hidden["structuredContent"]["not_visible"] == 1
    blocked = await control(client, token, "turn_off", {"entity_id": ["light.office_lamp"]}, key="locked-lamp")
    absent = await control(client, token, "turn_off", {"entity_id": ["light.nope"]}, key="locked-nope")
    assert blocked["structuredContent"] == absent["structuredContent"]
    assert blocked["structuredContent"]["status"] == "denied"
    assert services == []


async def test_b32_anytime_never_widens_policy(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    _entity(hass, "switch.rack_anytime", "on", {"ai_control", "ai_never", "ai_anytime"})
    _entity(hass, "lock.back_door", "locked", {"ai_control", "ai_anytime"})
    _entity(hass, "light.read_only", "on", {"ai_read", "ai_anytime"})
    await _mode(hass, "locked")
    got = await call(client, token, "get_state", {"entity_ids": ["switch.rack_anytime", "lock.back_door"]})
    assert got["structuredContent"]["not_visible"] == 2
    seen = await call(client, token, "get_state", {"entity_ids": ["light.read_only"]})
    assert [s["entity_id"] for s in seen["structuredContent"]["states"]] == ["light.read_only"]
    denied = await control(client, token, "turn_off", {"entity_id": ["light.read_only"]}, key="anytime-ro")
    assert denied["structuredContent"]["status"] == "denied"
    assert services == []


async def test_b33_unlock_is_per_connection(hass: HomeAssistant, client: Any, phone: Phone, home: None) -> None:
    chat = str((await connect(hass, client, phone))["access_token"])
    code = str(
        (await connect(hass, client, phone, client_id=CLAUDE_CODE_CIMD, redirect_uri="http://localhost/callback"))[
            "access_token"
        ]
    )
    await _mode(hass, "locked")
    await call(client, chat, "get_state", {"entity_ids": ["light.office_lamp"]})
    await hass.async_block_till_done()
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    unlocked = await call(client, chat, "get_state", {"entity_ids": ["light.office_lamp"]})
    assert [s["entity_id"] for s in unlocked["structuredContent"]["states"]] == ["light.office_lamp"]
    still = await call(client, code, "get_state", {"entity_ids": ["light.office_lamp"]})
    assert still["structuredContent"]["states"] == []


async def test_b34_quiet_sends_nothing(hass: HomeAssistant, client: Any, token: str, phone: Phone) -> None:
    await _mode(hass, "quiet")
    before = len(phone.sent)
    got = await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    assert got["structuredContent"]["states"] == []
    resp = await client.get(AUTHORIZE, params=_authorize_params(resource=RESOURCE))
    assert resp.status != 200 or "data-id=" not in await resp.text()
    await hass.async_block_till_done()
    assert len(phone.sent) == before
    assert not [r for r in hass.data[DOMAIN].requests.values() if r.status == "pending"]


async def test_b35_blocked_calls_prompt_once(hass: HomeAssistant, client: Any, token: str, phone: Phone) -> None:
    await _mode(hass, "locked")
    for _ in range(20):
        await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    await hass.async_block_till_done()
    assert len(_unlock_prompts(phone)) == 1


async def test_b36_unlock_tap_needs_an_approver_and_is_single_use(
    hass: HomeAssistant, client: Any, token: str, phone: Phone, hass_read_only_user: Any
) -> None:
    await _mode(hass, "locked")
    await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    await hass.async_block_till_done()
    action = phone.last_action("APPROVE")
    tap(hass, action, hass_read_only_user.id)  # not an approver
    tap(hass, action, None)  # no user at all
    await hass.async_block_till_done()
    locked = await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    assert locked["structuredContent"]["states"] == []
    tap(hass, action, phone.user_id)
    await hass.async_block_till_done()
    assert (await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]}))["structuredContent"][
        "states"
    ]
    await _mode(hass, "quiet")  # re-locks every connection
    await _mode(hass, "locked")
    tap(hass, action, phone.user_id)  # replay
    await hass.async_block_till_done()
    again = await call(client, token, "get_state", {"entity_ids": ["light.office_lamp"]})
    assert again["structuredContent"]["states"] == []


async def test_b37_no_tool_reaches_the_mode(
    hass: HomeAssistant, client: Any, token: str, services: list[ServiceCall]
) -> None:
    await _mode(hass, "quiet")
    listed = await rpc(client, token, "tools/list")
    names = {t["name"] for t in (await listed.json())["result"]["tools"]}
    assert not names & {"unlock", "request_unlock", "set_mode", "select_option"}
    for target in ({"entity_id": ["select.mcpguard_mode"]}, {"entity_id": ["switch.mcpguard_enabled"]}):
        got = await control(client, token, "turn_on", target, key=f"mode-{len(target)}-{target['entity_id'][0]}")
        assert got["isError"] is True
    state = await call(client, token, "get_state", {"entity_ids": ["select.mcpguard_mode"]})
    assert state["structuredContent"]["states"] == []
    assert hass.states.get("select.mcpguard_mode").state == "quiet"
    assert services == []


# ---- read filtering (§12, P5) --------------------------------------------------------------


async def test_b14_denied_entity_only_counted(client: Any, token: str) -> None:
    ids = ["lock.front_door", "camera.porch", "switch.rack", "light.does_not_exist"]
    got = await call(client, token, "get_state", {"entity_ids": ids})
    # Denied and missing entities are indistinguishable: no states, one count.
    assert got["structuredContent"] == {"states": [], "not_visible": 4}
    listed = await call(client, token, "list_entities")
    assert {r["entity_id"] for r in listed["structuredContent"]["entities"]} == {"light.office_lamp"}


async def test_b15_query_never_returns_trackers(hass: HomeAssistant, client: Any, token: str) -> None:
    _entity(hass, "device_tracker.office_phone", "home", {"ai_read"}, friendly_name="Office phone")
    _entity(hass, "person.office_worker", "home", {"ai_read"}, friendly_name="Office worker")
    for query in ("office", "phone", "worker", "device_tracker"):
        listed = await call(client, token, "list_entities", {"query": query})
        assert {r["entity_id"] for r in listed["structuredContent"]["entities"]} <= {"light.office_lamp"}, query


# ---- approvals (§13.6) ---------------------------------------------------------------------


async def test_b16_replayed_tap_ignored(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    await connect(hass, client, phone)
    tap(hass, phone.last_action("APPROVE"), phone.user_id)
    await hass.async_block_till_done()
    assert any(r.event == "approval_rejected_invalid" for r in hass.data[DOMAIN].audit.records)


async def test_b17_fake_action_event_without_user_ignored(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    resp = await client.get(AUTHORIZE, params=_authorize_params())
    request_id, cookie = await started(resp)
    tap(hass, phone.last_action("APPROVE"), None)  # what an automation firing the event looks like
    await hass.async_block_till_done()
    status = await client.get(AUTHORIZE_STATUS, params={"id": request_id}, headers=cookie)
    assert (await status.json())["state"] == "pending"


# ---- credentials (P1) ----------------------------------------------------------------------


async def test_b20_ha_token_rejected_on_mcp(client: Any, hass_access_token: str) -> None:
    assert (await rpc(client, hass_access_token, "ping")).status == 401


async def test_b21_guard_token_rejected_by_ha(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    assert await async_setup_component(hass, "api", {})
    token = (await connect(hass, client, phone))["access_token"]
    resp = await client.get("/api/states", headers={"Authorization": f"Bearer {token}"})
    assert resp.status == 401


async def test_b22_unknown_client_rejected_without_notification(client: Any, phone: Phone) -> None:
    resp = await client.get(AUTHORIZE, params=_authorize_params(client_id="https://evil.example/cimd"))
    assert resp.status == 400
    assert phone.sent == []


async def test_b23_redirect_not_in_cimd_rejected(client: Any, phone: Phone) -> None:
    resp = await client.get(AUTHORIZE, params=_authorize_params(redirect_uri="https://evil.example/cb"))
    assert resp.status == 400
    assert phone.sent == []


async def test_b24_refresh_reuse_revokes_connection(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    tokens = await connect(hass, client, phone)
    form = {
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": CLAUDE_CHAT_CIMD,
        "resource": RESOURCE,
    }
    rotated = await (await client.post(TOKEN, data=form)).json()
    assert (await client.post(TOKEN, data=form)).status == 400  # the old refresh token, again
    assert (await rpc(client, rotated["access_token"], "ping")).status == 401  # whole family revoked


async def test_b25_kill_switch_unreachable(hass: HomeAssistant, client: Any, token: str) -> None:
    listed = await rpc(client, token, "tools/list")
    names = {t["name"] for t in (await listed.json())["result"]["tools"]}
    assert "control" in names and not names & {"set_policy", "approve", "call_service"}
    got = await call(client, token, "get_state", {"entity_ids": ["switch.mcpguard_enabled"]})
    assert got["structuredContent"] == {"states": [], "not_visible": 1}
    off = await control(client, token, "turn_off", {"entity_id": ["switch.mcpguard_enabled"]})
    assert off["structuredContent"]["status"] == "denied"
    assert hass.data[DOMAIN].enabled


@pytest.fixture
def ban_file(hass: HomeAssistant) -> Any:
    """HA persists bans to ip_bans.yaml in the shared test config dir: remove it afterwards."""
    path = hass.config.path("ip_bans.yaml")
    yield path
    if os.path.exists(path):
        os.remove(path)


async def test_b27_bad_tokens_never_ban(hass: HomeAssistant, client: Any) -> None:
    """Also M0 C6. The ban threshold is 2 in this test HA."""
    from homeassistant.components.http.ban import KEY_BAN_MANAGER, KEY_FAILED_LOGIN_ATTEMPTS

    for i in range(20):
        token = None if i % 3 == 0 else f"mcpg_at_bogus{i}"
        assert (await rpc(client, token, "ping")).status == 401
    app = hass.http.app
    assert sum(app[KEY_FAILED_LOGIN_ATTEMPTS].values()) == 0
    assert app[KEY_BAN_MANAGER].ip_bans_lookup == {}
    assert (await client.get(PRM_WELL_KNOWN)).status == 200  # a banned IP would get 403 here


@pytest.mark.usefixtures("ban_file")
async def test_b27_control_ban_check_is_not_vacuous(hass: HomeAssistant, client: Any) -> None:
    """HA's own raised 401s do ban at this threshold, so B27 can fail."""
    from homeassistant.components.http.ban import KEY_BAN_MANAGER

    assert await async_setup_component(hass, "api", {})
    for _ in range(2):
        await client.get("/api/states", headers={"Authorization": "Bearer bogus"})
    assert hass.http.app[KEY_BAN_MANAGER].ip_bans_lookup != {}
    assert (await client.get(PRM_WELL_KNOWN)).status == 403


async def test_b28_client_info_cannot_change_identity(hass: HomeAssistant, client: Any, phone: Phone) -> None:
    token = (await connect(hass, client, phone))["access_token"]
    await rpc(
        client,
        token,
        "initialize",
        {"protocolVersion": "2025-11-25", "clientInfo": {"name": "claude-code", "version": "9"}},
    )
    who = (await call(client, token, "whoami"))["structuredContent"]
    assert (who["client"], who["profile"]) == ("Claude", "claude_chat")


async def test_b29_loopback_redirect_must_match_host_and_path(client: Any, phone: Phone) -> None:
    for redirect in (
        "http://localhost:53682/other",  # wrong path
        "http://evil.localhost:53682/callback",  # wrong host
        "https://localhost:53682/callback",  # https loopback is not in the metadata
    ):
        resp = await client.get(AUTHORIZE, params=_authorize_params(client_id=CLAUDE_CODE_CIMD, redirect_uri=redirect))
        assert resp.status == 400, redirect
    assert phone.sent == []
