"""A scratch Home Assistant with a realistic house, for UX checks and the README screenshots.

Never point this at a real instance: it onboards a new owner and drives the API as them.
See tools/demo/README.md for the full sequence. Every command runs from the repository root
inside the dev shell, for example `nix-shell --run 'python tools/demo/demo.py setup'`.

prepare   create .demo/config: demo configuration and a patched *copy* of the integration
setup     onboard (owner "Sam"), register a fake iPhone, run the MCP Guard config flow
story     build the house (areas, names, labels) and play two days of agent activity
stop      stop the demo Home Assistant
retime    (Home Assistant stopped) move the recorded activity onto the story's clock times
pending   (after a restart) unlock one agent and leave one connection request waiting
shots     take the README screenshots into docs/screenshots (needs Chromium)
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
from datetime import UTC, datetime, timedelta
import hashlib
import inspect
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit

import aiohttp
from aiohttp import web

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
STATE = ROOT / ".demo"
CONFIG = STATE / "config"
HA = "http://127.0.0.1:18123"
PUSH_PORT = 18124  # the fake phone's push URL; prompts land in `pushes`
CDP_PORT = 19222
RESOURCE = "https://guard.example.com/api/mcpguard/mcp"
REDIRECT = "http://127.0.0.1/callback"
VERIFIER = "verifier-" + "y" * 40
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()

# Neutral agent names for screenshots; the real defaults are product-specific.
DEMO_CLIENTS = {
    "https://assistant.example/client.json": ("Phone assistant", "claude_chat"),
    "https://devtools.example/client.json": ("Laptop coding agent", "claude_code"),
    "https://tablet.example/client.json": ("Kitchen tablet", "claude_chat"),
    "https://garden.example/client.json": ("Garden planner", "claude_chat"),
}

# ---- the house -------------------------------------------------------------------------------

AREAS = {
    "Basement": [
        "sensor.sump_pump_power",
        "sensor.sump_pit_level",
        "binary_sensor.sump_pump_running",
        "sensor.basement_humidity",
        "binary_sensor.basement_leak",
        "binary_sensor.basement_floor_wet",
        "sensor.hot_water_temperature",
        "water_heater.demo_water_heater_celsius",
        "climate.heatpump",
    ],
    "Kitchen": ["light.kitchen_lights", "cover.kitchen_window", "sensor.carbon_monoxide", "todo.shopping_list"],
    "Living room": [
        "light.living_room_rgbww_lights",
        "light.ceiling_lights",
        "cover.living_room_window",
        "fan.living_room_fan",
        "climate.hvac",
        "sensor.carbon_dioxide",
        "switch.decorative_lights",
        "switch.ac",
        "vacuum.demo_vacuum_0_ground_floor",
    ],
    "Bedroom": [
        "light.bed_light",
        "cover.bedroom_curtains",
        "fan.ceiling_fan",
        "sensor.bedroom_temperature",
        "climate.ecobee",
    ],
    "Office": ["light.office_rgbw_lights", "cover.office_blind"],
    "Hallway": [
        "light.entrance_color_white_lights",
        "binary_sensor.front_door",
        "cover.hall_window",
        "alarm_control_panel.security",
    ],
    "Garage": [
        "cover.garage_door",
        "sensor.power_consumption",
        "sensor.solar_production",
        "sensor.total_energy_kwh",
        "sensor.total_gas_m3",
    ],
    "Garden": [
        "valve.back_garden",
        "valve.front_garden",
        "valve.orchard",
        "valve.trees",
        "lawn_mower.my_lawn_mower",
        "sensor.garden_soil_moisture",
        "sensor.outside_temperature",
        "sensor.outside_humidity",
        "binary_sensor.movement_backyard",
        "cover.pergola_roof",
        "cover.front_gate",
    ],
}
NAMES = {
    "climate.hvac": "Living room thermostat",
    "climate.ecobee": "Bedroom thermostat",
    "climate.heatpump": "Heat pump",
    "switch.ac": "Air conditioner",
    "vacuum.demo_vacuum_0_ground_floor": "Robot vacuum",
    "lawn_mower.my_lawn_mower": "Lawn mower",
    "water_heater.demo_water_heater_celsius": "Hot water",
    "light.bed_light": "Bedside lamp",
    "light.living_room_rgbww_lights": "Living room lights",
    "light.office_rgbw_lights": "Office lights",
    "light.entrance_color_white_lights": "Entrance lights",
    "light.ceiling_lights": "Living room ceiling",
    "sensor.total_energy_kwh": "Energy today",
    "sensor.total_gas_m3": "Gas today",
    "weather.demo_weather_south": "Weather",
    "binary_sensor.basement_floor_wet": "Basement floor wet",
    "alarm_control_panel.security": "House alarm",
    "valve.back_garden": "Back garden sprinkler",
    "valve.front_garden": "Front garden sprinkler",
    "valve.orchard": "Orchard drip line",
    "valve.trees": "Tree drip line",
}
# Demo entities that would clutter the Entities tab.
HIDE_PREFIX = (
    "sensor.backup_",
    "event.",
    "button.",
    "date.",
    "datetime.",
    "time.",
    "text.",
    "number.",
    "update.",
    "notify.",
    "sensor.sun_",
    "binary_sensor.sun_",
    "fan.percentage_",
    "fan.preset_",
    "vacuum.demo_vacuum_1",
    "vacuum.demo_vacuum_2",
    "vacuum.demo_vacuum_3",
    "vacuum.demo_vacuum_4",
    "select.speed",
    "sensor.outside_temperature_battery",
    "binary_sensor.outside_temperature_battery",
    "sensor.carbon_dioxide_battery",
    "sensor.total_energy_mwh",
    "sensor.total_gas_ft3",
    "sensor.thermostat",
    "water_heater.demo_water_heater",
    "weather.demo_weather_north",
)
LABELS = {
    "ai_read": [
        "sensor.sump_pump_power",
        "sensor.sump_pit_level",
        "binary_sensor.sump_pump_running",
        "sensor.basement_humidity",
        "binary_sensor.basement_leak",
        "binary_sensor.basement_floor_wet",
        "sensor.hot_water_temperature",
        "sensor.carbon_monoxide",
        "sensor.carbon_dioxide",
        "sensor.bedroom_temperature",
        "sensor.power_consumption",
        "sensor.solar_production",
        "sensor.total_energy_kwh",
        "sensor.total_gas_m3",
        "sensor.garden_soil_moisture",
        "sensor.outside_temperature",
        "sensor.outside_humidity",
        "binary_sensor.movement_backyard",
        "weather.demo_weather_south",
        "todo.shopping_list",
        "binary_sensor.front_door",
    ],
    "ai_control": [
        "light.kitchen_lights",
        "light.living_room_rgbww_lights",
        "light.ceiling_lights",
        "light.bed_light",
        "light.office_rgbw_lights",
        "light.entrance_color_white_lights",
        "fan.living_room_fan",
        "fan.ceiling_fan",
        "switch.decorative_lights",
        "cover.kitchen_window",
        "cover.living_room_window",
        "cover.office_blind",
        "cover.bedroom_curtains",
        "vacuum.demo_vacuum_0_ground_floor",
    ],
    "ai_ask": [
        "climate.hvac",
        "climate.ecobee",
        "climate.heatpump",
        "switch.ac",
        "cover.garage_door",
        "valve.back_garden",
        "valve.front_garden",
        "lawn_mower.my_lawn_mower",
        "water_heater.demo_water_heater_celsius",
    ],
    "ai_never": ["device_tracker.sam_s_phone", "person.sam", "cover.front_gate"],
}
ANYTIME = [
    "sensor.sump_pump_power",
    "sensor.sump_pit_level",
    "binary_sensor.sump_pump_running",
    "binary_sensor.basement_leak",
    "binary_sensor.basement_floor_wet",
]


def at(days_ago: int, clock: str) -> float:
    """A local time on a day relative to today, so Activity reads Today / Yesterday."""
    day = datetime.now().astimezone() - timedelta(days=days_ago)
    h, m, *s = (int(x) for x in clock.split(":"))
    return day.replace(hour=h, minute=m, second=s[0] if s else 0, microsecond=0).timestamp()


# ---- shared helpers --------------------------------------------------------------------------


async def wait_for_ha() -> None:
    async with aiohttp.ClientSession() as s:
        for _ in range(180):
            try:
                if (await s.get(f"{HA}/manifest.json")).status == 200:
                    await asyncio.sleep(3)  # let integrations finish setting up
                    return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(1)
    sys.exit(f"Home Assistant is not answering at {HA}")


class Session:
    """The owner's REST and WebSocket session, from the refresh token `setup` saved."""

    async def __aenter__(self) -> Session:
        t = json.loads((STATE / "tokens.json").read_text())
        self.s = aiohttp.ClientSession()
        r = await self.s.post(
            f"{HA}/auth/token",
            data={"grant_type": "refresh_token", "refresh_token": t["refresh_token"], "client_id": HA + "/"},
        )
        t["access_token"] = (await r.json())["access_token"]
        t["expires"] = int(time.time() * 1000) + 1_800_000
        (STATE / "tokens.json").write_text(json.dumps(t))
        self.t = t
        self.h = {"Authorization": f"Bearer {t['access_token']}"}
        self.ws = await self.s.ws_connect(f"{HA}/api/websocket")
        await self.ws.receive_json()
        await self.ws.send_json({"type": "auth", "access_token": t["access_token"]})
        await self.ws.receive_json()
        self.n = 0
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.ws.close()
        await self.s.close()

    async def cmd(self, payload: dict[str, Any]) -> Any:
        self.n += 1
        await self.ws.send_json({"id": self.n, **payload})
        while True:
            m = await self.ws.receive_json()
            if m.get("id") == self.n:
                if not m.get("success", True):
                    raise RuntimeError(f"{payload['type']}: {m.get('error')}")
                return m.get("result")

    async def mcp(self, token: str, name: str, args: dict[str, Any] | None = None) -> Any:
        r = await self.s.post(
            f"{HA}/api/mcpguard/mcp",
            headers={"Authorization": f"Bearer {token}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}},
        )
        return (await r.json()).get("result", {}).get("structuredContent")


class Phone:
    """Receives the fake iPhone's pushes and taps their buttons."""

    def __init__(self) -> None:
        self.pushes: list[dict[str, Any]] = []

    async def __aenter__(self) -> Phone:
        async def push(request: web.Request) -> web.Response:
            self.pushes.append(await request.json())
            return web.json_response({}, status=201)

        app = web.Application()
        app.router.add_post("/push", push)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", PUSH_PORT).start()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.runner.cleanup()

    async def tap(self, s: aiohttp.ClientSession, headers: dict[str, str], kind: str = "APPROVE") -> None:
        for _ in range(60):
            acts = [
                a["action"] for p in self.pushes for a in p.get("data", {}).get("actions", []) if kind in a["action"]
            ]
            if acts:
                break
            await asyncio.sleep(0.2)
        else:
            raise RuntimeError(f"no {kind} prompt arrived")
        await s.post(f"{HA}/api/events/mobile_app_notification_action", headers=headers, json={"action": acts[-1]})
        self.pushes.clear()
        await asyncio.sleep(0.5)


def _replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if text.count(old) != 1:
        sys.exit(f"demo patch no longer applies to {path.relative_to(CONFIG)}; update tools/demo/demo.py")
    path.write_text(text.replace(old, new))


# ---- commands --------------------------------------------------------------------------------


def prepare() -> None:
    if (CONFIG / ".storage").exists():
        sys.exit(".demo/config already holds an instance; delete .demo/ to start again")
    CONFIG.mkdir(parents=True, exist_ok=True)
    for name in ("configuration.yaml", "scenes.yaml"):
        shutil.copy(HERE / name, CONFIG / name)
    dest = CONFIG / "custom_components" / "mcpguard"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(ROOT / "custom_components" / "mcpguard", dest, ignore=shutil.ignore_patterns("__pycache__"))
    # The copy accepts the neutral demo clients and answers their metadata without fetching it.
    clients = "".join(
        f'    "{cid}": {{"name": "{name}", "profile": "{prof}"}},\n' for cid, (name, prof) in DEMO_CLIENTS.items()
    )
    _replace_once(
        dest / "const.py",
        '    CLAUDE_CHAT_CIMD: {"name": "Claude chat", "profile": "claude_chat"},\n'
        '    CLAUDE_CODE_CIMD: {"name": "Claude Code", "profile": "claude_code"},\n',
        "    # DEMO COPY: neutral clients\n" + clients,
    )
    _replace_once(
        dest / "http" / "oauth.py",
        "async def fetch_cimd(rt: Runtime, client_id: str) -> dict[str, Any] | None:\n",
        "async def fetch_cimd(rt: Runtime, client_id: str) -> dict[str, Any] | None:\n"
        '    if client_id.endswith(".example/client.json"):  # DEMO COPY\n'
        '        return {"client_id": client_id, "client_name": rt.clients()[client_id]["name"],\n'
        f'                "redirect_uris": ["{REDIRECT}"]}}\n',
    )
    print(f"ready: start Home Assistant with  nix-shell --run 'hass --skip-pip -c {CONFIG.relative_to(ROOT)}'")


async def setup() -> None:
    async with Phone() as phone, aiohttp.ClientSession() as s:
        cid = HA + "/"
        r = await s.post(
            f"{HA}/api/onboarding/users",
            json={
                "client_id": cid,
                "name": "Sam",
                "username": "owner",
                "password": "demo-only-password",
                "language": "en",
            },
        )
        code = (await r.json())["auth_code"]
        tokens = await (
            await s.post(f"{HA}/auth/token", data={"grant_type": "authorization_code", "code": code, "client_id": cid})
        ).json()
        h = {"Authorization": f"Bearer {tokens['access_token']}"}
        for step in ("core_config", "analytics"):
            await s.post(f"{HA}/api/onboarding/{step}", headers=h)
        await s.post(f"{HA}/api/onboarding/integration", headers=h, json={"client_id": cid, "redirect_uri": cid})
        r = await s.post(
            f"{HA}/api/mobile_app/registrations",
            headers=h,
            json={
                "app_id": "io.robbie.HomeAssistant",
                "app_name": "Home Assistant",
                "app_version": "2026.12",
                "device_name": "Sam's phone",
                "manufacturer": "Apple",
                "model": "iPhone",
                "os_name": "iOS",
                "os_version": "18.0",
                "supports_encryption": False,
                "app_data": {"push_token": "fake", "push_url": f"http://127.0.0.1:{PUSH_PORT}/push"},
            },
        )
        assert r.status == 201, await r.text()
        await asyncio.sleep(2)
        entries = await (await s.get(f"{HA}/api/config/config_entries/entry", headers=h)).json()
        device = next(e["entry_id"] for e in entries if e["domain"] == "mobile_app")
        flow = await (
            await s.post(
                f"{HA}/api/config/config_entries/flow",
                headers=h,
                json={"handler": "mcpguard", "show_advanced_options": False},
            )
        ).json()
        url = f"{HA}/api/config/config_entries/flow/{flow['flow_id']}"

        async def step(data: dict[str, Any]) -> dict[str, Any]:
            return await (await s.post(url, headers=h, json=data)).json()

        await step({"external_url": "https://guard.example.com"})
        await step({"approver_devices": [device]})
        await phone.tap(s, h)  # the config flow's test prompt
        for _ in range(50):
            res = await (await s.get(url, headers=h)).json()
            if res.get("step_id") == "preset":
                break
            await step({})
            await asyncio.sleep(0.2)
        await step({"preset": "lights_climate"})
        res = await step({})
        print("MCP Guard entry:", res.get("type"))
        STATE.mkdir(exist_ok=True)
        (STATE / "tokens.json").write_text(
            json.dumps({"access_token": tokens["access_token"], "refresh_token": tokens["refresh_token"]})
        )


async def story() -> None:
    marks: list[tuple[float, float]] = []  # (wall clock, story clock); `retime` maps one onto the other

    async def mark(days_ago: int, clock: str) -> None:
        await asyncio.sleep(0.4)
        marks.append((time.time(), at(days_ago, clock)))
        await asyncio.sleep(0.05)

    def key() -> str:
        return "k" + str(time.time_ns())

    async with Phone() as phone, Session() as c:

        async def oauth(client_id: str) -> str:
            r = await c.s.get(
                f"{HA}/api/mcpguard/oauth/authorize",
                params={
                    "response_type": "code",
                    "client_id": client_id,
                    "redirect_uri": REDIRECT,
                    "code_challenge": CHALLENGE,
                    "code_challenge_method": "S256",
                    "state": "s",
                    "resource": RESOURCE,
                    "scope": "mcp",
                },
            )
            rid = (await r.text()).split("data-id='")[1].split("'")[0]
            cookie = {"Cookie": f"mcpg_bind={r.cookies['mcpg_bind'].value}"}
            await phone.tap(c.s, c.h)
            body = await (
                await c.s.get(f"{HA}/api/mcpguard/oauth/authorize/status", params={"id": rid}, headers=cookie)
            ).json()
            code = parse_qs(urlsplit(body["redirect"]).query)["code"][0]
            tok = await (
                await c.s.post(
                    f"{HA}/api/mcpguard/oauth/token",
                    data={
                        "grant_type": "authorization_code",
                        "code": code,
                        "client_id": client_id,
                        "redirect_uri": REDIRECT,
                        "code_verifier": VERIFIER,
                        "resource": RESOURCE,
                    },
                )
            ).json()
            return str(tok["access_token"])

        def mode(option: str) -> Any:
            return c.cmd(
                {
                    "type": "call_service",
                    "domain": "select",
                    "service": "select_option",
                    "service_data": {"entity_id": "select.mcpguard_mode", "option": option},
                }
            )

        # Two days ago, evening: the house is set up.
        await mark(2, "19:20")
        areas = {a["name"].lower(): a["area_id"] for a in await c.cmd({"type": "config/area_registry/list"})}
        for name in AREAS:
            if name.lower() not in areas:
                areas[name.lower()] = (await c.cmd({"type": "config/area_registry/create", "name": name}))["area_id"]
        reg = {e["entity_id"]: e for e in await c.cmd({"type": "config/entity_registry/list"})}
        for name, ids in AREAS.items():
            for eid in ids:
                e = reg.get(eid)
                if e and e.get("device_id"):  # demo entities take their area from the device
                    await c.cmd(
                        {
                            "type": "config/device_registry/update",
                            "device_id": e["device_id"],
                            "area_id": areas[name.lower()],
                        }
                    )
                elif e:
                    await c.cmd(
                        {"type": "config/entity_registry/update", "entity_id": eid, "area_id": areas[name.lower()]}
                    )
        for eid, name in NAMES.items():
            e = reg.get(eid)
            if e and e.get("device_id"):  # renaming the device avoids "Device Entity" doubled names
                await c.cmd(
                    {"type": "config/device_registry/update", "device_id": e["device_id"], "name_by_user": name}
                )
            elif e:
                await c.cmd({"type": "config/entity_registry/update", "entity_id": eid, "name": name})
        for e in await c.cmd({"type": "config/entity_registry/list"}):
            if e["entity_id"].startswith(HIDE_PREFIX):
                await c.cmd({"type": "config/entity_registry/update", "entity_id": e["entity_id"], "hidden_by": "user"})
        for role, ids in LABELS.items():
            await c.cmd({"type": "mcpguard/labels/apply", "entity_ids": ids, "role": role})
        await mark(2, "19:31")
        await c.cmd({"type": "mcpguard/labels/apply", "entity_ids": ANYTIME, "anytime": True})
        await mode("locked")
        await mark(2, "19:40")
        pump = await c.cmd({"type": "mcpguard/tokens/create_static", "name": "Sump pump watch", "profile": "log_agent"})
        await mark(2, "19:52")
        weather = await c.cmd(
            {"type": "mcpguard/tokens/create_static", "name": "Weather statistics", "profile": "log_agent"}
        )

        # Yesterday.
        await mark(1, "08:05")
        tablet = await oauth("https://tablet.example/client.json")
        await mark(1, "18:02")
        phone_agent = await oauth("https://assistant.example/client.json")
        await mark(1, "18:04")
        await c.mcp(phone_agent, "list_areas")
        await mark(1, "18:04:20")
        lights = {"target": {"entity_id": ["light.living_room_rgbww_lights"]}, "action": "turn_on"}
        await c.mcp(phone_agent, "control", {**lights, "idempotency_key": key()})  # locked: prompts to unlock
        await mark(1, "18:05:10")
        await phone.tap(c.s, c.h)
        await mark(1, "18:05:30")
        await c.mcp(phone_agent, "control", {**lights, "idempotency_key": key()})
        await mark(1, "19:41")
        await c.mcp(
            phone_agent, "get_state", {"entity_ids": ["sensor.outside_temperature", "weather.demo_weather_south"]}
        )
        await mark(1, "20:15")
        laptop = await oauth("https://devtools.example/client.json")
        await mark(1, "20:16")
        await c.mcp(laptop, "list_entities", {"domain": "sensor"})
        await mark(1, "22:30")
        await c.cmd(
            {
                "type": "call_service",
                "domain": "scene",
                "service": "turn_on",
                "service_data": {"entity_id": "scene.goodnight"},
            }
        )

        # Last night: quiet mode turns away a curious tablet; the anytime pump sensors still answer.
        await mark(0, "02:13")
        await c.mcp(tablet, "list_entities", {"domain": "lock"})
        await mark(0, "02:13:05")
        await c.mcp(
            tablet,
            "control",
            {"target": {"entity_id": ["lock.front_door"]}, "action": "turn_off", "idempotency_key": key()},
        )
        await mark(0, "02:13:09")
        await c.mcp(tablet, "get_state", {"entity_ids": ["camera.demo_camera"]})
        await mark(0, "04:45")
        await c.mcp(pump["token"], "list_entities")
        await mark(0, "04:45:04")
        since = datetime.fromtimestamp(at(1, "09:00")).astimezone().isoformat()
        await c.mcp(
            pump["token"],
            "get_history",
            {"entity_ids": ["sensor.sump_pump_power", "sensor.sump_pit_level"], "start": since},
        )
        await mark(0, "05:30")
        await c.mcp(
            weather["token"],
            "get_history",
            {
                "entity_ids": ["sensor.outside_temperature", "sensor.outside_humidity"],
                "start": (datetime.now().astimezone() - timedelta(days=365)).isoformat(),
            },
        )
        await mark(0, "07:00")
        await mode("locked")

        # This morning.
        await mark(0, "07:12")
        await c.mcp(phone_agent, "get_state", {"entity_ids": ["climate.ecobee", "sensor.bedroom_temperature"]})
        await mark(0, "07:12:40")
        await phone.tap(c.s, c.h)
        await mark(0, "07:13")
        await c.mcp(
            phone_agent,
            "control",
            {"target": {"entity_id": ["light.kitchen_lights"]}, "action": "turn_on", "idempotency_key": key()},
        )
        await mark(0, "07:13:30")
        await c.mcp(
            phone_agent,
            "control",
            {
                "target": {"entity_id": ["climate.ecobee"]},
                "action": "set_temperature",
                "value": 21,
                "idempotency_key": key(),
            },
        )
        await mark(0, "08:39")
        conns = (await c.cmd({"type": "mcpguard/connections/list"}))["connections"]
        lap = next(x for x in conns if x["client_name"] == "Laptop coding agent")
        await c.cmd({"type": "mcpguard/connections/unlock", "connection_id": lap["id"]})
        await mark(0, "08:40")
        await c.mcp(
            laptop,
            "get_history",
            {
                "entity_ids": ["sensor.power_consumption", "sensor.solar_production"],
                "start": (datetime.now().astimezone() - timedelta(days=30)).isoformat(),
            },
        )
        await mark(0, "09:05")
        await c.mcp(
            pump["token"], "get_state", {"entity_ids": ["sensor.sump_pit_level", "binary_sensor.basement_leak"]}
        )
        marks.append((time.time(), marks[-1][1] + 30))
    (STATE / "marks.json").write_text(json.dumps(marks))
    print("story recorded; stop Home Assistant, then run `retime`")


def retime() -> None:
    """Move audit records and connection times from when the story ran to the story's clock."""
    storage = CONFIG / ".storage"
    marks = json.loads((STATE / "marks.json").read_text())
    setup_at = at(2, "19:05")
    seen: dict[int, int] = {}

    def remap(wall: float, spread: bool = True) -> float:
        idx = max((i for i, (w, _) in enumerate(marks) if wall >= w), default=-1)
        base = marks[idx][1] if idx >= 0 else setup_at
        if not spread:
            return base + 2
        k = seen.get(idx, 0)
        seen[idx] = k + 1
        return base + k * 3  # records in one step stay in order, a few seconds apart

    audit_path = storage / "mcpguard.audit"
    audit = json.loads(audit_path.read_text())
    for r in audit["data"]["records"]:
        wall = datetime.fromisoformat(r["ts"].replace("Z", "+00:00")).timestamp()
        new = datetime.fromtimestamp(remap(wall), UTC)
        r["ts"] = new.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        if r.get("source_ip"):
            r["source_ip"] = "203.0.113.42"  # documentation range (RFC 5737)
    audit_path.write_text(json.dumps(audit))
    conns_path = storage / "mcpguard.connections"
    conns = json.loads(conns_path.read_text())
    ips = {"Phone assistant": "203.0.113.42", "Laptop coding agent": "198.51.100.7"}
    for c in conns["data"]["connections"]:
        c["created_at"] = remap(c["created_at"], False)
        if c.get("last_used_at"):
            c["last_used_at"] = remap(c["last_used_at"], False)
        if c.get("last_ip"):
            c["last_ip"] = ips.get(c["client_name"], "192.0.2.24")
    conns_path.write_text(json.dumps(conns))
    print("retimed; start Home Assistant again, then run `pending`")


async def pending() -> None:
    async with Session() as c:
        # configuration.yaml moves HTTP to 127.0.0.1:18123; keep it, or a confirm dialog covers the panel.
        with contextlib.suppress(RuntimeError):  # nothing to confirm
            await c.cmd({"type": "http/config/promote"})
        conns = (await c.cmd({"type": "mcpguard/connections/list"}))["connections"]
        phone = next(x for x in conns if x["client_name"] == "Phone assistant")
        await c.cmd({"type": "mcpguard/connections/unlock", "connection_id": phone["id"]})
        # A connection request that stays open (requests live in memory, so do this after restarts).
        await c.s.get(
            f"{HA}/api/mcpguard/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": "https://garden.example/client.json",
                "redirect_uri": REDIRECT,
                "code_challenge": CHALLENGE,
                "code_challenge_method": "S256",
                "state": "s",
                "resource": RESOURCE,
                "scope": "mcp",
            },
        )
    print("ready for `shots`")


FIND = """const find = (root, tag) => { for (const el of root.querySelectorAll('*')) {
  if (el.tagName === tag) return el; if (el.shadowRoot) { const f = find(el.shadowRoot, tag); if (f) return f; } }
  return null; };"""


async def shots() -> None:
    dest = ROOT / "docs" / "screenshots"
    async with Session() as c:
        stored = {**c.t, "token_type": "Bearer", "expires_in": 1800, "hassUrl": HA, "clientId": HA + "/"}
    proc = subprocess.Popen(
        [
            "chromium",
            "--headless=new",
            f"--remote-debugging-port={CDP_PORT}",
            "--no-first-run",
            f"--user-data-dir={STATE / 'chromium'}",
            "--hide-scrollbars",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        async with aiohttp.ClientSession() as s:
            for _ in range(50):
                try:
                    pages = await (await s.get(f"http://127.0.0.1:{CDP_PORT}/json")).json()
                    if pages:
                        break
                except aiohttp.ClientError:
                    pass
                await asyncio.sleep(0.2)
            ws = await s.ws_connect(
                next(p for p in pages if p["type"] == "page")["webSocketDebuggerUrl"], max_msg_size=0
            )
            n = 0
            errors: list[str] = []

            async def cdp(method: str, **params: object) -> dict[str, Any]:
                nonlocal n
                n += 1
                await ws.send_json({"id": n, "method": method, "params": params})
                while True:
                    msg = await ws.receive_json()
                    if msg.get("method") == "Runtime.exceptionThrown":
                        errors.append(json.dumps(msg["params"]["exceptionDetails"])[:300])
                    if msg.get("id") == n:
                        return dict(msg.get("result", {}))

            async def js(code: str) -> Any:
                res = await cdp(
                    "Runtime.evaluate",
                    expression="(async () => {" + FIND + code + "})()",
                    awaitPromise=True,
                    returnByValue=True,
                )
                return res["result"].get("value")

            async def page(path: str, height: int) -> None:
                await cdp(
                    "Emulation.setDeviceMetricsOverride", width=1440, height=height, deviceScaleFactor=1, mobile=False
                )
                await cdp("Page.navigate", url=HA + path)
                await asyncio.sleep(10)

            async def snap(name: str, clip: dict[str, float]) -> None:
                data = (await cdp("Page.captureScreenshot", format="png", clip={**clip, "scale": 1}))["data"]
                (dest / f"{name}.png").write_bytes(base64.b64decode(data))
                print("saved", name)

            await cdp("Runtime.enable")
            await cdp("Page.enable")
            await cdp("Page.navigate", url=HA + "/")
            await asyncio.sleep(2)
            await cdp(
                "Runtime.evaluate", expression=f"localStorage.setItem('hassTokens', {json.dumps(json.dumps(stored))})"
            )
            # Connections: the cards only. Activity and Entities: the panel without the sidebar.
            await page("/mcpguard/connections", 1100)
            r = await js("""const p = find(document, 'MCPGUARD-PANEL');
              const cards = p.shadowRoot.querySelectorAll('ha-card');
              const a = cards[0].getBoundingClientRect(); const b = cards[cards.length - 1].getBoundingClientRect();
              return {x: b.x, y: a.y, width: b.width, height: b.bottom - a.y};""")
            await snap(
                "connections", {"x": r["x"] - 1, "y": r["y"] - 1, "width": r["width"] + 2, "height": r["height"] + 2}
            )
            await page("/mcpguard/activity", 1300)
            bottom = await js("""const p = find(document, 'MCPGUARD-PANEL');
              return p.shadowRoot.querySelector('ha-card').getBoundingClientRect().bottom;""")
            await snap("activity", {"x": 256, "y": 0, "width": 1184, "height": min(int(bottom) + 24, 1240)})
            await page("/mcpguard/entities", 1100)
            await js("""const a = find(document, 'MCPGUARD-ACCESS');
              a._profile = 'claude_chat'; await a._loadEntities();
              a._filters = {...a._filters, area: 'basement'}; return 1;""")
            await asyncio.sleep(3)
            bottom = await js("""const a = find(document, 'MCPGUARD-ACCESS');
              const t = find(a.shadowRoot, 'HA-DATA-TABLE');
              const rows = t.shadowRoot.querySelectorAll('.mdc-data-table__row');
              return rows[rows.length - 1].getBoundingClientRect().bottom;""")
            await snap("entities", {"x": 256, "y": 0, "width": 1184, "height": int(bottom) + 24})
            print("console errors:", errors or "none")
            await ws.close()
    finally:
        proc.terminate()


async def stop() -> None:
    async with Session() as c:
        await c.s.post(f"{HA}/api/services/homeassistant/stop", headers=c.h)
    for _ in range(60):
        try:
            async with aiohttp.ClientSession() as s:
                await s.get(f"{HA}/manifest.json")
        except aiohttp.ClientError:
            print("Home Assistant stopped")
            return
        await asyncio.sleep(1)


COMMANDS = {
    "prepare": prepare,
    "setup": setup,
    "story": story,
    "retime": retime,
    "pending": pending,
    "shots": shots,
    "stop": stop,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    command = COMMANDS[sys.argv[1]]
    if inspect.iscoroutinefunction(command):
        asyncio.run(wait_for_ha())
        asyncio.run(command())
    else:
        command()
