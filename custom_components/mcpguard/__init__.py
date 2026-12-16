"""MCP Guard: a permission and approval gateway between AI agents and Home Assistant."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from urllib.parse import urlsplit

from aiohttp.test_utils import make_mocked_request
from awesomeversion import AwesomeVersion, AwesomeVersionException

from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.config_entries import ConfigEntry
import homeassistant.const as ha_const
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from . import access, panel, websocket, websocket_policy
from .approvals.broker import Broker
from .audit import AuditLog
from .const import (
    APPROVER_REPORT_DAYS,
    CONF_APPROVER_DEVICES,
    CONF_EXTERNAL_URL,
    CONF_LABELS,
    CONF_PANEL_APPROVERS,
    CONF_SYSTEM_USER,
    DOMAIN,
    LABEL_ANYTIME,
    MIN_HA_VERSION,
    MODE_LOCKED,
    MODE_QUIET,
    NAME,
    PRM_WELL_KNOWN,
)
from .http import mcp_view, oauth
from .policy.presets import ensure_label
from .policy.schema import PolicyError, parse_policy
from .runtime import RateLimiter, Runtime
from .store import TokenStore

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SELECT, Platform.SENSOR, Platform.SWITCH]
# Set up from the UI only; any `mcpguard:` key in configuration.yaml is rejected.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
VIEWS_REGISTERED = f"{DOMAIN}_views"

type McpGuardConfigEntry = ConfigEntry[Runtime]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    websocket.async_register(hass)
    websocket_policy.async_register(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: McpGuardConfigEntry) -> bool:
    await _ensure_system_user(hass, entry)
    _ensure_anytime_label(hass, entry)

    try:
        policy, policy_error = parse_policy(dict(entry.options)), None
        ir.async_delete_issue(hass, DOMAIN, "policy_invalid")
    except PolicyError as err:
        policy, policy_error = None, str(err)
        _LOGGER.error("MCP Guard policy is invalid, denying everything: %s", err)
        ir.async_create_issue(
            hass,
            DOMAIN,
            "policy_invalid",
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="policy_invalid",
            translation_placeholders={"error": str(err)[:200]},
        )

    store = TokenStore(hass)
    await store.async_load()
    audit = AuditLog(hass)
    await audit.async_load()
    broker = Broker(
        hass,
        audit,
        approver_entry_ids=list(entry.data.get(CONF_APPROVER_DEVICES, [])),
        panel_user_ids=list(entry.data.get(CONF_PANEL_APPROVERS, [])),
    )
    rt = Runtime(
        hass=hass, entry=entry, store=store, audit=audit, broker=broker, policy=policy, policy_error=policy_error
    )
    if policy is not None:
        rt.limit_read_conn = RateLimiter(policy.limits.read_calls_per_minute, 60)
    entry.runtime_data = rt
    hass.data[DOMAIN] = rt

    if not hass.data.get(VIEWS_REGISTERED):
        # aiohttp cannot remove routes, so views are registered once per HA run and
        # answer 404 while the integration is not loaded (they look up hass.data).
        for view in (*oauth.VIEWS, mcp_view.McpView, panel.PanelAssetView):
            hass.http.register_view(view())
        hass.data[VIEWS_REGISTERED] = True

    broker.async_start()
    entry.async_on_unload(broker.async_stop)

    async def _housekeeping(_now: object) -> None:
        try:
            await store.async_prune()
        except Exception:
            _LOGGER.exception("Could not prune stored MCP Guard tokens")
        oauth.prune_requests(rt)
        broker.prune()
        try:
            _check_approvers(hass, rt)
        except Exception:
            _LOGGER.exception("Could not check MCP Guard approver health")

    entry.async_on_unload(async_track_time_interval(hass, _housekeeping, timedelta(minutes=10)))
    if policy is not None and (qh := policy.approvals.quiet_hours) is not None:
        # §10.8: quiet hours are triggers, not a continuous check: scenes and automations can
        # change the mode in between, and the last change wins. The restored mode wins at start-up.
        @callback
        def _quiet_start(_now: object) -> None:
            access.set_mode(rt, MODE_QUIET, source="quiet_hours")

        @callback
        def _quiet_end(_now: object) -> None:
            if rt.mode == MODE_QUIET:
                access.set_mode(rt, MODE_LOCKED, source="quiet_hours")

        for when, action in ((qh.start, _quiet_start), (qh.end, _quiet_end)):
            entry.async_on_unload(async_track_time_change(hass, action, hour=when.hour, minute=when.minute, second=0))
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    if hass.is_running:
        await _startup_checks(hass, rt)
    else:

        async def _on_started(_event: Event) -> None:
            if hass.data.get(DOMAIN) is rt:
                await _startup_checks(hass, rt)

        entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _on_started))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    access.restore_unlocks(rt)  # after the select restored the mode
    await panel.async_register_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: McpGuardConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        runtime = entry.runtime_data
        try:
            await runtime.audit.async_flush()
        except Exception:
            _LOGGER.exception("Could not flush MCP Guard audit log while unloading")
        try:
            await runtime.store.async_save()
        except Exception:
            _LOGGER.exception("Could not save MCP Guard connections while unloading")
        if hass.data.get(DOMAIN) is runtime:
            hass.data.pop(DOMAIN)
            panel.async_remove_panel(hass)
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if (user_id := entry.data.get(CONF_SYSTEM_USER)) and (user := await hass.auth.async_get_user(user_id)):
        await hass.auth.async_remove_user(user)
    await TokenStore(hass).async_remove()
    await AuditLog(hass).async_remove()


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


@callback
def _ensure_anytime_label(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Entries created before §10.8 have no AI anytime label: add it (before the reload listener)."""
    labels = entry.options.get(CONF_LABELS)
    if isinstance(labels, dict) and labels and LABEL_ANYTIME not in labels:
        label_id = ensure_label(hass, LABEL_ANYTIME)
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_LABELS: {**labels, LABEL_ANYTIME: label_id}}
        )


async def _ensure_system_user(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """§7.9: a non-admin system user so the logbook attributes MCP Guard's actions."""
    user_id = entry.data.get(CONF_SYSTEM_USER)
    if user_id and await hass.auth.async_get_user(user_id):
        return
    user = await hass.auth.async_create_system_user(NAME, group_ids=[GROUP_ID_USER])
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_SYSTEM_USER: user.id})


async def _startup_checks(hass: HomeAssistant, rt: Runtime) -> None:
    _check_ha_version(hass)
    _check_external_url(hass, rt)
    _check_approvers(hass, rt)
    await _check_prm_route(hass, rt)
    if hass.config_entries.async_entries("mcp_server"):
        ir.async_create_issue(
            hass,
            DOMAIN,
            "builtin_mcp_enabled",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="builtin_mcp_enabled",
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, "builtin_mcp_enabled")


def _valid_external_url(url: object) -> bool:
    if not isinstance(url, str) or not url.strip():
        return False
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and parsed.path in ("", "/")
        and not parsed.query
        and not parsed.fragment
    )


def _check_external_url(hass: HomeAssistant, rt: Runtime) -> None:
    """§14.7: without an external HTTPS URL Claude cannot reach MCP Guard."""
    if _valid_external_url(rt.entry.data.get(CONF_EXTERNAL_URL)):
        ir.async_delete_issue(hass, DOMAIN, "no_external_url")
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        "no_external_url",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="no_external_url",
    )


def _check_ha_version(hass: HomeAssistant) -> None:
    """§17.4: minimum supported HA version."""
    version = str(ha_const.__version__)
    try:
        supported = AwesomeVersion(version) >= AwesomeVersion(MIN_HA_VERSION)
    except AwesomeVersionException:
        supported = False
    if supported:
        ir.async_delete_issue(hass, DOMAIN, "unsupported_ha")
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        "unsupported_ha",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="unsupported_ha",
        translation_placeholders={"version": version, "min_version": MIN_HA_VERSION},
    )


def _approver_reported_since(hass: HomeAssistant, entry: ConfigEntry, cutoff: datetime) -> bool:
    """Whether a mobile_app device has reported to HA at or after cutoff."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    entities = list(er.async_entries_for_config_entry(entity_registry, entry.entry_id))
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        entities.extend(er.async_entries_for_device(entity_registry, device.id, include_disabled_entities=True))
    seen: set[str] = set()
    for registry_entry in entities:
        if registry_entry.entity_id in seen:
            continue
        seen.add(registry_entry.entity_id)
        state = hass.states.get(registry_entry.entity_id)
        if state is not None and max(state.last_reported, state.last_updated) >= cutoff:
            return True
    modified_at = getattr(entry, "modified_at", None)
    return isinstance(modified_at, datetime) and modified_at >= cutoff


def _check_approvers(hass: HomeAssistant, rt: Runtime) -> None:
    """§14.7: no configured approver device has reported in 14 days."""
    cutoff = dt_util.utcnow() - timedelta(days=APPROVER_REPORT_DAYS)
    configured = set(rt.entry.data.get(CONF_APPROVER_DEVICES) or [])
    entries = [entry for entry in hass.config_entries.async_entries("mobile_app") if entry.entry_id in configured]
    if entries and any(_approver_reported_since(hass, entry, cutoff) for entry in entries):
        ir.async_delete_issue(hass, DOMAIN, "no_approvers")
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        "no_approvers",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="no_approvers",
    )


def _handler_uses_prm_view(handler: object) -> bool:
    """Check the registered HA view wrapper rather than trusting the path alone."""
    if isinstance(getattr(handler, "__self__", None), oauth.PrmWellKnownView):
        return True
    for cell in getattr(handler, "__closure__", None) or ():
        try:
            value = cell.cell_contents
        except ValueError:
            continue
        if isinstance(value, oauth.PrmWellKnownView):
            return True
    return False


async def _check_prm_route(hass: HomeAssistant, rt: Runtime) -> None:
    """§7.2: HA core has a catch-all under /.well-known/oauth-protected-resource/.

    Our exact route wins by aiohttp's resolution order (M0 C2). If that ever
    changes, or another handler occupies the same path, advertise the fallback
    location instead and tell the owner.
    """
    app = hass.http.app
    canonical: object = None
    handler: object = None
    try:
        match = await app.router.resolve(make_mocked_request("GET", PRM_WELL_KNOWN, app=app))
        route = getattr(match, "route", None)
        canonical = getattr(getattr(route, "resource", None), "canonical", None)
        handler = getattr(route, "handler", None)
    except Exception:  # noqa: BLE001
        pass
    owned = canonical == PRM_WELL_KNOWN and _handler_uses_prm_view(handler)
    rt.metadata_fallback = not owned
    if rt.metadata_fallback:
        _LOGGER.warning("%s is served by %s, using the fallback metadata location", PRM_WELL_KNOWN, canonical)
        ir.async_create_issue(
            hass,
            DOMAIN,
            "metadata_fallback",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="metadata_fallback",
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, "metadata_fallback")
