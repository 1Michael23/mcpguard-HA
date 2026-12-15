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

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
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

from ..conftest import RESOURCE, Phone, call, challenge, connect, rpc, started, tap

pytestmark = pytest.mark.usefixtures("cimd")

PLAN = Path(__file__).parents[2] / "mcpguard-ha-plan.md"

# Cases that need a feature not built yet. Remove a case from here when its test lands.
PENDING: dict[str, str] = {
    "B4": "M3: control with area_id target expansion",
    "B5": "M3: control with label_id target expansion",
    "B6": "M3: floor_id expansion and the entities-per-call ask threshold (I5)",
    "B7": "M3: helper group expansion",
    "B8": "M3: nested group depth limit",
    "B10": "M3: assert no tool reaches homeassistant.* once control exists",
    "B11": "M5: run_script allowlist",
    "B12": "M5: run_script declared variables",
    "B13": "M3: control value ranges",
    "B15": "M3: device_tracker is always denied today; revisit with name matching in list_entities",
    "B18": "M4: re-resolution at commit voids a changed proposal",
    "B19": "M3: idempotency keys",
    "B26": "M5: options flow scripts allowlist (I7)",
}


def _entity(hass: HomeAssistant, entity_id: str, state: str, labels: set[str], **attrs: Any) -> None:
    domain, object_id = entity_id.split(".")
    reg = er.async_get(hass)
    reg.async_get_or_create(domain, "test", object_id, suggested_object_id=object_id)
    if labels:
        reg.async_update_entity(entity_id, labels=labels)
    hass.states.async_set(entity_id, state, attrs)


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


# ---- read filtering (§12, P5) --------------------------------------------------------------


async def test_b14_denied_entity_only_counted(client: Any, token: str) -> None:
    ids = ["lock.front_door", "camera.porch", "switch.rack", "light.does_not_exist"]
    got = await call(client, token, "get_state", {"entity_ids": ids})
    # Denied and missing entities are indistinguishable: no states, one count.
    assert got["structuredContent"] == {"states": [], "not_visible": 4}
    listed = await call(client, token, "list_entities")
    assert {r["entity_id"] for r in listed["structuredContent"]["entities"]} == {"light.office_lamp"}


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


async def test_b25_kill_switch_unreachable(client: Any, token: str) -> None:
    listed = await rpc(client, token, "tools/list")
    names = {t["name"] for t in (await listed.json())["result"]["tools"]}
    assert names == {"whoami", "list_entities", "get_state", "get_history", "list_areas"}  # nothing writes
    got = await call(client, token, "get_state", {"entity_ids": ["switch.mcpguard_enabled"]})
    assert got["structuredContent"] == {"states": [], "not_visible": 1}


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
