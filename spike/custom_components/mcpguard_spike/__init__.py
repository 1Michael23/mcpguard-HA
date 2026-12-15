"""MCP Guard M0 spike: a throwaway integration that tests the plan's blocking assumptions.

Configured in YAML on purpose (no config flow to build for a spike):

    mcpguard_spike:
      approver_devices: ["Pixel 8"]      # mobile_app device names
      metadata_mode: well_known          # or: fallback
      access_token_ttl: 300              # short, to watch clients refresh
      allow_any_client: false
      enable_dcr: false

Remove this integration before installing the real mcpguard: it owns the same paths.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import logging
from typing import Any

from aiohttp import __version__ as aiohttp_version
from aiohttp.test_utils import make_mocked_request
import voluptuous as vol

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, __version__ as ha_version
from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType

from . import oauth, views
from .const import (
    ASM_WELL_KNOWN,
    CLAUDE_CHAT_CIMD,
    CLAUDE_CODE_CIMD,
    CONF_ACCESS_TTL,
    CONF_ALLOW_ANY_CLIENT,
    CONF_ALLOWED_CLIENTS,
    CONF_APPROVER_USERS,
    CONF_AUTH_REQUIRED,
    CONF_DEVICES,
    CONF_ENABLE_DCR,
    CONF_METADATA_MODE,
    CONF_PROMPT_TTL,
    DOMAIN,
    MCP_PATH,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
)
from .data import SpikeData
from .obs import Observations
from .prompts import PromptBroker

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Optional(CONF_DEVICES, default=[]): vol.All(cv.ensure_list, [cv.string]),
                vol.Optional(CONF_ALLOWED_CLIENTS, default=[CLAUDE_CHAT_CIMD, CLAUDE_CODE_CIMD]): vol.All(
                    cv.ensure_list, [cv.string]
                ),
                vol.Optional(CONF_ALLOW_ANY_CLIENT, default=False): cv.boolean,
                vol.Optional(CONF_ENABLE_DCR, default=False): cv.boolean,
                vol.Optional(CONF_METADATA_MODE, default="well_known"): vol.In(["well_known", "fallback"]),
                vol.Optional(CONF_ACCESS_TTL, default=300): vol.All(int, vol.Range(min=30, max=3600)),
                vol.Optional(CONF_PROMPT_TTL, default=300): vol.All(int, vol.Range(min=30, max=900)),
                vol.Optional(CONF_AUTH_REQUIRED, default=True): cv.boolean,
                vol.Optional(CONF_APPROVER_USERS, default=[]): vol.All(cv.ensure_list, [cv.string]),
                vol.Optional("base_url"): cv.url,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)

# Paths whose routing winner we want to know in-process (C2, C3).
ROUTE_PROBES = (
    PRM_WELL_KNOWN,
    PRM_FALLBACK,
    ASM_WELL_KNOWN,
    MCP_PATH,
    "/.well-known/oauth-protected-resource",
    "/.well-known/oauth-protected-resource/api/mcp",
    "/.well-known/oauth-authorization-server",
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    conf: dict[str, Any] = config.get(DOMAIN, CONFIG_SCHEMA({DOMAIN: {}})[DOMAIN])
    obs = Observations(hass)
    await obs.async_load()
    broker = PromptBroker(
        hass, obs, conf[CONF_DEVICES], conf[CONF_PROMPT_TTL], conf[CONF_AUTH_REQUIRED],
        conf[CONF_APPROVER_USERS],
    )
    spike = SpikeData(hass=hass, conf=conf, obs=obs, broker=broker)
    hass.data[DOMAIN] = spike

    for view in (*views.VIEWS, *oauth.VIEWS):
        hass.http.register_view(view())
    broker.async_start()

    async def send_test_prompt(call: ServiceCall) -> None:
        prompt = await broker.create(
            "test",
            "MCP Guard test",
            call.data.get("message", "Tap Approve with the phone unlocked to prove the round trip."),
        )
        obs.add("service.send_test_prompt", prompt=prompt.id, called_by=call.context.user_id)

    async def decide(call: ServiceCall) -> None:
        """Panel-approval stand-in (plan uses an admin WS command)."""
        prompt = broker.prompts.get(call.data["prompt_id"])
        obs.add("service.decide", prompt=call.data["prompt_id"], decision=call.data["decision"],
                called_by=call.context.user_id, found=prompt is not None)
        if prompt is None or prompt.state not in ("sent", "delivered"):
            return
        prompt.state = "approved" if call.data["decision"] == "approve" else "rejected"
        prompt.decided_by_user = call.context.user_id
        prompt.decided_via = "service"
        prompt._bump()  # noqa: SLF001
        if prompt.on_decided:
            prompt.on_decided(prompt)

    async def clear(call: ServiceCall) -> None:
        obs.clear()

    async_register_admin_service(
        hass, DOMAIN, "send_test_prompt", send_test_prompt,
        vol.Schema({vol.Optional("message"): cv.string}),
    )
    async_register_admin_service(
        hass, DOMAIN, "decide", decide,
        vol.Schema({vol.Required("prompt_id"): cv.string, vol.Required("decision"): vol.In(["approve", "reject"])}),
    )
    async_register_admin_service(hass, DOMAIN, "clear_observations", clear, vol.Schema({}))

    async def _on_started(_event: Event | None = None) -> None:
        obs.facts = await _collect_facts(hass, spike)
        obs.add("startup.facts", **obs.facts)

    if hass.is_running:
        hass.async_create_task(_on_started())
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _on_started)
    return True


async def _collect_facts(hass: HomeAssistant, spike: SpikeData) -> dict[str, Any]:
    """Q1, Q2, Q5 and environment facts, collected once HA has started."""
    facts: dict[str, Any] = {
        "ha_version": ha_version,
        "aiohttp_version": aiohttp_version,
        "mcp_lib": await hass.async_add_executor_job(_pkg_version, "mcp"),
        "mcp_lib_importable": importlib.util.find_spec("mcp") is not None,
        "mcp_server_loaded": "mcp_server" in hass.config.components,
        "cloud_loaded": "cloud" in hass.config.components,
        "base_url_used": spike.base_url(),
        "resource_metadata_url": spike.resource_metadata_url(),
        "approvers": [a.__dict__ for a in spike.broker.approvers()],
        "approver_user_ids": sorted(spike.broker.approver_user_ids()),
        "all_mobile_app_devices": [
            {"device_name": e.data.get("device_name"), "os": e.data.get("os_name"),
             "app_version": e.data.get("app_version"), "user_id": e.data.get("user_id")}
            for e in hass.config_entries.async_entries("mobile_app")
        ],
    }
    # Q2: can we read the Nabu Casa URL (and custom domains)?
    try:
        from homeassistant.components import cloud  # noqa: PLC0415

        facts["cloud_remote_ui_url"] = _try(lambda: cloud.async_remote_ui_url(hass))
        facts["cloud_remote_ui_urls"] = _try(lambda: cloud.async_remote_ui_urls(hass))
        facts["cloud_logged_in"] = _try(lambda: cloud.async_is_logged_in(hass))
        facts["cloud_connected"] = _try(lambda: cloud.async_is_connected(hass))
    except ImportError as err:
        facts["cloud_import_error"] = repr(err)
    for label, kwargs in {
        "get_url_external_only": {"allow_internal": False},
        "get_url_prefer_cloud": {"allow_internal": False, "prefer_cloud": True},
        "get_url_ssl_standard": {"allow_internal": False, "require_ssl": True, "require_standard_port": True},
    }.items():
        try:
            facts[label] = get_url(hass, **kwargs)
        except NoURLAvailableError:
            facts[label] = None

    # Q1: which resource wins for each path in HA's own router?
    router = hass.http.app.router
    winners = {}
    for path in ROUTE_PROBES:
        try:
            match = await router.resolve(make_mocked_request("GET", path, app=hass.http.app))
        except Exception as err:  # noqa: BLE001
            winners[path] = {"error": repr(err)}
            continue
        route = getattr(match, "route", None)
        resource = getattr(route, "resource", None)
        winners[path] = {
            "http_exception": getattr(match, "http_exception", None) and repr(match.http_exception),
            "resource": getattr(resource, "canonical", None),
        }
    facts["route_winners"] = winners
    facts["well_known_resources_in_order"] = [
        r.canonical for r in router.resources() if r.canonical.startswith("/.well-known")
    ]
    return facts


def _pkg_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def _try(fn: Any) -> Any:
    try:
        return fn()
    except Exception as err:  # noqa: BLE001
        return f"error: {err!r}"

