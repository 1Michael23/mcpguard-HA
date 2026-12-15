"""Rules and searches by area, floor and integration: policy, list_entities, audit and rule editing."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import yaml

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import (
    area_registry as ar,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)

from custom_components.mcpguard.audit import AuditRecord
from custom_components.mcpguard.const import CONF_PROFILES, DOMAIN

from ..conftest import Phone, call, connect, control

pytestmark = pytest.mark.usefixtures("cimd")


async def _ws(ws: Any, payload: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json_auto_id(payload)
    return await ws.receive_json()


@pytest.fixture
async def house(hass: HomeAssistant, guard: MockConfigEntry) -> dict[str, str]:
    floor = fr.async_get(hass).async_create("Upstairs")
    bedroom = ar.async_get(hass).async_create("Bedroom", floor_id=floor.floor_id)
    kitchen = ar.async_get(hass).async_create("Kitchen")
    reg = er.async_get(hass)
    for platform, eid, area in (
        ("hue", "light.bed", bedroom.id),
        ("hue", "light.kitchen", kitchen.id),
        ("zha", "light.porch", None),
    ):
        domain, object_id = eid.split(".")
        reg.async_get_or_create(domain, platform, object_id, suggested_object_id=object_id)
        reg.async_update_entity(eid, area_id=area, labels={"ai_read"})
        hass.states.async_set(eid, "off")
    return {"floor": floor.floor_id, "bedroom": bedroom.id, "kitchen": kitchen.id}


async def _save(ws: Any, policy: dict[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": f"{DOMAIN}/policy/save", **extra}
    if policy is not None:
        payload["policy"] = policy
    got = await _ws(ws, payload)
    assert got["success"] is True, got
    return dict(got["result"])


async def _policy(ws: Any) -> dict[str, Any]:
    return deepcopy((await _ws(ws, {"type": f"{DOMAIN}/policy/get"}))["result"]["policy"])


async def test_rules_by_integration_floor_and_area(
    hass: HomeAssistant,
    guard: MockConfigEntry,
    house: dict[str, str],
    client: Any,
    phone: Phone,
    hass_ws_client: Any,
    services: list[ServiceCall],
) -> None:
    ws = await hass_ws_client(hass)
    policy = await _policy(ws)
    chat = policy[CONF_PROFILES]["claude_chat"]
    chat["control"]["allow"] = {"labels": ["ai_control"], "integrations": ["hue"]}

    # A dry run reports the impact without changing anything.
    dry = await _save(ws, policy, validate_only=True)
    assert dry["valid"] is True and dry["impact"]["claude_chat"]["allow"] == 2
    assert "saved" not in dry
    assert "integrations" not in guard.options[CONF_PROFILES]["claude_chat"]["control"]["allow"]

    saved = await _save(ws, policy)
    assert saved["saved"] is True
    await hass.async_block_till_done()  # the options update reloads the entry
    assert guard.options[CONF_PROFILES]["claude_chat"]["control"]["allow"]["integrations"] == ["hue"]
    change = next(r for r in hass.data[DOMAIN].audit.records if r.event == "policy_changed")
    assert change.detail["source"] == "builder"

    token = str((await connect(hass, client, phone))["access_token"])
    ok = await control(client, token, "turn_on", {"entity_id": ["light.bed", "light.kitchen"]})
    assert ok["structuredContent"]["status"] == "done"
    zha = await control(client, token, "turn_on", {"entity_id": ["light.porch"]}, key="zha-light")
    assert zha["structuredContent"]["status"] == "denied"

    # Deny by floor wins over the integration allow (deny is evaluated last).
    chat["control"]["deny"] = {"floors": [house["floor"]]}
    await _save(ws, policy)
    await hass.async_block_till_done()
    upstairs = await control(client, token, "turn_on", {"entity_id": ["light.bed"]}, key="floor-denied")
    assert upstairs["structuredContent"]["status"] == "denied"

    got = (await _ws(ws, {"type": f"{DOMAIN}/policy/get"}))["result"]
    integrations = {c["value"]: c["count"] for c in got["choices"]["integrations"]}
    assert integrations["hue"] == 2 and integrations["zha"] == 1
    assert {"value": house["floor"], "label": "Upstairs", "count": 1} in got["choices"]["floors"]
    assert "control" in {t["name"] for t in got["tools"] if t["available"]}
    assert got["usage"]["claude_chat"]  # the connection uses it
    assert {"kind": "connection", "name": "Claude"} in got["usage"]["claude_chat"]


async def test_draft_is_evaluated_without_saving(
    hass: HomeAssistant, guard: MockConfigEntry, house: dict[str, str], hass_ws_client: Any
) -> None:
    ws = await hass_ws_client(hass)
    policy = await _policy(ws)
    policy[CONF_PROFILES]["claude_chat"]["control"]["ask"] = {"areas": [house["kitchen"]]}
    got = await _ws(ws, {"type": f"{DOMAIN}/policy/entities", "profile": "claude_code", "policy": policy})
    rows = {r[0]: dict(zip(got["result"]["columns"], r, strict=True)) for r in got["result"]["rows"]}
    assert rows["light.kitchen"]["control"] == "ask"  # inherited by claude_code
    assert rows["light.kitchen"]["control_rule"] == f"area:{house['kitchen']}"
    assert got["result"]["areas"][house["bedroom"]] == ["Bedroom", house["floor"]]
    assert house["kitchen"] not in str(guard.options)


async def test_yaml_round_trip_and_errors(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any, tmp_path: Any
) -> None:
    ws = await hass_ws_client(hass)
    text = (await _ws(ws, {"type": f"{DOMAIN}/policy/get"}))["result"]["yaml"]
    assert text.startswith("# MCP Guard policy") and "claude_chat:" in text
    same = await _save(ws, yaml=text, validate_only=True)
    assert same["valid"] is True and same["policy"] == {k: guard.options[k] for k in same["policy"]}

    secret = tmp_path / "secret.yaml"
    secret.write_text("profiles: {}")
    for bad, needle in (
        ("profiles: [", "line"),
        ("- just a list", "mapping"),
        (f"profiles: !include {secret}", "YAML error"),
        ("profiles: {}\nkill_switch: false", "unknown top-level key"),
        ("profiles:\n  claude_chat:\n    read: {allow: {planets: [mars]}}", "planets"),
        ("labels: {}\nprofiles:\n  only_me: {}", "unknown top-level key"),
        ("profiles:\n  only_me: {}", "still used by"),
        (
            "profiles:\n  p0: &base {}\n" + "".join(f"  p{i}: *base\n" for i in range(1, 40)),
            "too many YAML aliases",
        ),
    ):
        got = await _save(ws, yaml=bad, validate_only=True)
        assert got["valid"] is False, bad
        assert any(needle in e for e in got["errors"]), (bad, got["errors"])
    assert guard.options[CONF_PROFILES].keys() >= {"claude_chat", "claude_code", "log_agent"}


async def test_yaml_quiet_hours_without_quotes(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    ws = await hass_ws_client(hass)
    policy = await _policy(ws)
    text = yaml.safe_dump({CONF_PROFILES: policy[CONF_PROFILES]})
    text += "approvals:\n  quiet_hours: {start: 22:30, end: 07:00}\n"
    got = await _save(ws, yaml=text)
    assert got["policy"]["approvals"]["quiet_hours"] == {"start": "22:30", "end": "07:00"}
    await hass.async_block_till_done()
    assert hass.data[DOMAIN].policy.approvals.quiet_hours is not None
    change = next(r for r in hass.data[DOMAIN].audit.records if r.event == "policy_changed")
    assert change.detail["source"] == "yaml"


async def test_static_token_profile_cannot_gain_ask_tier(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any
) -> None:
    ws = await hass_ws_client(hass)
    created = await _ws(ws, {"type": f"{DOMAIN}/tokens/create_static", "name": "Bot", "profile": "log_agent"})
    assert created["success"] is True
    policy = await _policy(ws)
    policy[CONF_PROFILES]["log_agent"]["ask_tier"] = True
    got = await _save(ws, policy)
    assert got["valid"] is False and "static token" in got["errors"][0]
    del policy[CONF_PROFILES]["log_agent"]
    assert "still used by" in (await _save(ws, policy))["errors"][0]


async def test_policy_commands_are_admin_only(
    hass: HomeAssistant, guard: MockConfigEntry, hass_ws_client: Any, hass_read_only_user: Any
) -> None:
    refresh = await hass.auth.async_create_refresh_token(hass_read_only_user, "places-test")
    ws = await hass_ws_client(hass, access_token=hass.auth.async_create_access_token(refresh))
    got = await _ws(ws, {"type": f"{DOMAIN}/policy/save", "yaml": "profiles: {}"})
    assert got["error"]["code"] == "unauthorized"


async def test_bulk_labels(
    hass: HomeAssistant, guard: MockConfigEntry, house: dict[str, str], hass_ws_client: Any
) -> None:
    reg = er.async_get(hass)
    lr.async_get(hass).async_create("Bedroom stuff")
    reg.async_update_entity("light.bed", labels={"ai_read", "bedroom_stuff"})
    ws = await hass_ws_client(hass)
    request = {"type": f"{DOMAIN}/labels/apply", "role": "ai_control"}
    targets = ["light.bed", "light.kitchen", "light.ghost", "switch.mcpguard_enabled"]
    got = await _ws(ws, {**request, "entity_ids": targets})
    assert got["result"] == {"changed": 2, "skipped": 2}
    assert reg.async_get("light.bed").labels == {"ai_control", "bedroom_stuff"}  # other labels kept
    cleared = await _ws(ws, {**request, "role": None, "entity_ids": ["light.bed"]})
    assert cleared["result"]["changed"] == 1
    assert reg.async_get("light.bed").labels == {"bedroom_stuff"}
    bad = await _ws(ws, {**request, "role": "ai_protected", "entity_ids": ["light.bed"]})
    assert bad["success"] is False
    assert any(r.event == "labels_changed" for r in hass.data[DOMAIN].audit.records)


async def test_list_entities_by_floor_and_integration(
    hass: HomeAssistant, house: dict[str, str], client: Any, phone: Phone
) -> None:
    token = str((await connect(hass, client, phone))["access_token"])

    async def ids(**args: Any) -> set[str]:
        got = await call(client, token, "list_entities", args)
        return {r["entity_id"] for r in got["structuredContent"]["entities"]}

    assert await ids(floor="upstairs") == {"light.bed"}  # names match case-insensitively
    assert await ids(floor=house["floor"]) == {"light.bed"}
    assert await ids(integration="zha") == {"light.porch"}
    assert await ids(integration="hue", area="Kitchen") == {"light.kitchen"}
    assert await ids(floor="Cellar") == set()


async def test_audit_search_by_place(
    hass: HomeAssistant, guard: MockConfigEntry, house: dict[str, str], hass_ws_client: Any
) -> None:
    rt = hass.data[DOMAIN]
    for eid in ("light.bed", "light.kitchen", "light.porch"):
        rt.audit.records.append(AuditRecord(tool="get_state", resolved_entities=[eid], decision="allow", outcome="ok"))
    ws = await hass_ws_client(hass)

    async def touched(**filters: str) -> list[list[str]]:
        got = await _ws(ws, {"type": f"{DOMAIN}/audit/query", **filters})
        return [r["resolved_entities"] for r in got["result"]["records"]]

    assert await touched(area_id=house["kitchen"]) == [["light.kitchen"]]
    assert await touched(floor_id=house["floor"]) == [["light.bed"]]
    assert await touched(integration="zha") == [["light.porch"]]
    assert await touched(integration="hue", area_id=house["bedroom"]) == [["light.bed"]]
    facets = (await _ws(ws, {"type": f"{DOMAIN}/audit/query"}))["result"]["facets"]
    assert {"value": house["bedroom"], "label": "Bedroom"} in facets["areas"]
    assert [f["value"] for f in facets["integrations"]] == ["hue", "zha"]
