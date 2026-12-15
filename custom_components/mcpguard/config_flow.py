"""Config and options flows (plan §14.1, §14.2)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urlsplit

import probatio as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .approvals.broker import APPROVED, Broker, list_approvers
from .const import (
    CONF_APPROVALS,
    CONF_APPROVER_DEVICES,
    CONF_EXTERNAL_URL,
    CONF_PANEL_APPROVERS,
    DEFAULT_EXPIRY,
    DOMAIN,
    MCP_PATH,
    NAME,
)
from .policy.presets import PRESET_LOOK, PRESETS, apply_assignments, ensure_labels, preset_assignments
from .policy.schema import default_policy_options, valid_hhmm

_LOGGER = logging.getLogger(__name__)

TEST_TIMEOUT = 120


def detect_external_url(hass: HomeAssistant) -> str | None:
    """Nabu Casa first (custom domain before the instance domain), then the configured external URL."""
    if "cloud" in hass.config.components:
        try:
            from homeassistant.components import cloud  # noqa: PLC0415

            urls = cloud.async_remote_ui_urls(hass) if hasattr(cloud, "async_remote_ui_urls") else []
            if urls:
                return str(urls[0])
            return cloud.async_remote_ui_url(hass)
        except Exception:  # noqa: BLE001 - not logged in, remote UI off, ...
            pass
    try:
        return get_url(hass, allow_internal=False, require_ssl=True)
    except NoURLAvailableError:
        return None


def _valid_external(url: str) -> bool:
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    return (
        p.scheme == "https"
        and bool(p.hostname)
        and p.username is None
        and p.password is None
        and p.path in ("", "/")
        and not p.query
        and not p.fragment
    )


def _device_options(hass: HomeAssistant) -> list[SelectOptionDict]:
    out = []
    for entry in hass.config_entries.async_entries("mobile_app"):
        if entry.disabled_by is not None or not entry.data.get("user_id"):
            continue
        name = str(entry.data.get("device_name", entry.title))
        os_name = entry.data.get("os_name") or "?"
        out.append(SelectOptionDict(value=entry.entry_id, label=f"{name} ({os_name})"))
    return out


async def _admin_options(hass: HomeAssistant) -> list[SelectOptionDict]:
    users = await hass.auth.async_get_users()
    return [
        SelectOptionDict(value=u.id, label=u.name or u.id)
        for u in users
        if u.is_admin and u.is_active and not u.system_generated
    ]


def _multi(options: list[SelectOptionDict]) -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST))


class McpGuardConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._preset = PRESET_LOOK
        self._assignments: dict[str, str] = {}
        self._test_task: asyncio.Task[bool] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return McpGuardOptionsFlow()

    # 1. external URL -------------------------------------------------------------

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = str(user_input[CONF_EXTERNAL_URL]).strip().rstrip("/")
            if _valid_external(url):
                self._data[CONF_EXTERNAL_URL] = url
                return await self.async_step_approvers()
            errors[CONF_EXTERNAL_URL] = "invalid_url"
        detected = detect_external_url(self.hass)
        if detected and not _valid_external(detected.strip().rstrip("/")):
            detected = None
        submitted = str(user_input.get(CONF_EXTERNAL_URL, "")).strip() if user_input is not None else ""
        builtin = bool(self.hass.config_entries.async_entries("mcp_server"))
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_EXTERNAL_URL, default=submitted or detected or ""): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.URL)
                    )
                }
            ),
            errors=errors,
            description_placeholders={
                "builtin_warning": (
                    "Warning: Home Assistant's built-in MCP Server is set up. It is a second door "
                    "for agents that MCP Guard does not control; remove it once MCP Guard works."
                    if builtin
                    else ""
                )
            },
        )

    # 2. approvers --------------------------------------------------------------------

    async def async_step_approvers(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        devices = _device_options(self.hass)
        if not devices:
            return self.async_abort(reason="no_mobile_app")
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get(CONF_APPROVER_DEVICES):
                self._data[CONF_APPROVER_DEVICES] = list(user_input[CONF_APPROVER_DEVICES])
                self._data[CONF_PANEL_APPROVERS] = list(user_input.get(CONF_PANEL_APPROVERS, []))
                return await self.async_step_test_prompt()
            errors[CONF_APPROVER_DEVICES] = "no_devices"
        panel_default = list(user_input.get(CONF_PANEL_APPROVERS, [])) if user_input is not None else []
        return self.async_show_form(
            step_id="approvers",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_APPROVER_DEVICES): _multi(devices),
                    vol.Optional(CONF_PANEL_APPROVERS, default=panel_default): _multi(await _admin_options(self.hass)),
                }
            ),
            errors=errors,
        )

    # 3. test prompt ---------------------------------------------------------------

    async def _run_test(self) -> bool:
        broker = Broker(self.hass, None, approver_entry_ids=self._data[CONF_APPROVER_DEVICES])
        broker.async_start()
        try:
            prompt = await broker.create(
                "test",
                f"{NAME} test",
                "Unlock your phone and tap Approve to finish setting up MCP Guard.",
                ttl=TEST_TIMEOUT,
            )
            await broker.wait(prompt.id, TEST_TIMEOUT)
            return prompt.state == APPROVED
        finally:
            broker.async_stop()

    async def async_step_test_prompt(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._test_task is None:
            self._test_task = self.hass.async_create_task(self._run_test(), eager_start=False)
        if not self._test_task.done():
            return self.async_show_progress(
                step_id="test_prompt", progress_action="wait_for_phone", progress_task=self._test_task
            )
        try:
            ok = self._test_task.result()
        except Exception:
            _LOGGER.exception("Test prompt failed")
            ok = False
        self._test_task = None
        return self.async_show_progress_done(next_step_id="preset" if ok else "test_failed")

    async def async_step_test_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return await self.async_step_test_prompt()
        return self.async_show_form(step_id="test_failed", data_schema=vol.Schema({}))

    # 4. preset ----------------------------------------------------------------------------

    async def async_step_preset(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._preset = user_input["preset"]
            self._assignments = preset_assignments(self.hass, self._preset)
            return await self.async_step_preview()
        return self.async_show_form(
            step_id="preset",
            data_schema=vol.Schema(
                {
                    vol.Required("preset", default=PRESET_LOOK): SelectSelector(
                        SelectSelectorConfig(
                            options=list(PRESETS), translation_key="preset", mode=SelectSelectorMode.LIST
                        )
                    )
                }
            ),
        )

    # 5. preview ---------------------------------------------------------------------------

    async def async_step_preview(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            keep = set(user_input.get("entities", []))
            labels = await ensure_labels(self.hass)
            apply_assignments(self.hass, labels, {e: r for e, r in self._assignments.items() if e in keep})
            options = default_policy_options(labels)
            return self.async_create_entry(
                title=NAME,
                data=self._data,
                options=options,
                description_placeholders={"url": self._data[CONF_EXTERNAL_URL] + MCP_PATH},
            )
        reads = sum(1 for r in self._assignments.values() if r == "ai_read")
        controls = sum(1 for r in self._assignments.values() if r == "ai_control")
        asks = sum(1 for r in self._assignments.values() if r == "ai_ask")
        choices = {eid: f"{eid} ({role.removeprefix('ai_')})" for eid, role in sorted(self._assignments.items())}
        return self.async_show_form(
            step_id="preview",
            data_schema=vol.Schema({vol.Optional("entities", default=list(choices)): cv.multi_select(choices)}),
            description_placeholders={
                "read": str(reads + controls + asks),
                "control": str(controls),
                "ask": str(asks),
            },
        )


class McpGuardOptionsFlow(OptionsFlow):
    """Approvers, expiry, quiet hours and limits. Profiles are edited in the panel (M5)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        opts = dict(entry.options)
        approvals = dict(opts.get(CONF_APPROVALS, {}))
        limits = dict(opts.get("limits", {}))
        device_options = _device_options(self.hass)
        admin_options = await _admin_options(self.hass)
        device_ids = {str(option["value"]) for option in device_options}
        admin_ids = {str(option["value"]) for option in admin_options}
        errors: dict[str, str] = {}
        if user_input is not None:
            start = str(user_input.get("quiet_start") or "").strip()
            end = str(user_input.get("quiet_end") or "").strip()
            if not user_input.get(CONF_APPROVER_DEVICES):
                errors[CONF_APPROVER_DEVICES] = "no_devices"
            if start and not _hhmm_ok(start):
                errors["quiet_start"] = "invalid_quiet_hours"
            elif end and not _hhmm_ok(end):
                errors["quiet_end"] = "invalid_quiet_hours"
            elif bool(start) != bool(end):
                errors["quiet_start" if start else "quiet_end"] = "invalid_quiet_hours"
            if not errors:
                approvals["expiry_seconds"] = int(user_input["expiry_seconds"])
                approvals["quiet_hours"] = {"start": start, "end": end} if start and end else None
                limits["entities_per_call"] = int(user_input["entities_per_call"])
                limits["control_calls_per_hour"] = int(user_input["control_calls_per_hour"])
                opts[CONF_APPROVALS] = approvals
                opts["limits"] = limits
                data = {
                    **entry.data,
                    CONF_APPROVER_DEVICES: list(user_input[CONF_APPROVER_DEVICES]),
                    CONF_PANEL_APPROVERS: list(user_input.get(CONF_PANEL_APPROVERS, [])),
                }
                # Update both together so the entry reloads once, not twice.
                self.hass.config_entries.async_update_entry(entry, data=data, options=opts)
                return self.async_create_entry(data=opts)
        submitted = user_input or {}
        qh = approvals.get("quiet_hours") or {}
        approver_default = [
            str(value)
            for value in submitted.get(
                CONF_APPROVER_DEVICES,
                list_ids(self.hass, entry.data.get(CONF_APPROVER_DEVICES, [])),
            )
            if str(value) in device_ids
        ]
        panel_default = [
            str(value)
            for value in submitted.get(CONF_PANEL_APPROVERS, entry.data.get(CONF_PANEL_APPROVERS, []))
            if str(value) in admin_ids
        ]
        expiry_default = submitted.get("expiry_seconds", approvals.get("expiry_seconds", DEFAULT_EXPIRY))
        quiet_start_default = submitted.get("quiet_start", qh.get("start"))
        quiet_end_default = submitted.get("quiet_end", qh.get("end"))
        entities_default = submitted.get("entities_per_call", limits.get("entities_per_call", 10))
        control_default = submitted.get("control_calls_per_hour", limits.get("control_calls_per_hour", 30))
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_APPROVER_DEVICES, default=approver_default): _multi(device_options),
                    vol.Optional(CONF_PANEL_APPROVERS, default=panel_default): _multi(admin_options),
                    vol.Required("expiry_seconds", default=expiry_default): vol.All(
                        vol.Coerce(int), vol.Range(60, 900)
                    ),
                    vol.Optional("quiet_start", description={"suggested_value": quiet_start_default}): cv.string,
                    vol.Optional("quiet_end", description={"suggested_value": quiet_end_default}): cv.string,
                    vol.Required("entities_per_call", default=entities_default): vol.All(
                        vol.Coerce(int), vol.Range(1, 50)
                    ),
                    vol.Required("control_calls_per_hour", default=control_default): vol.All(
                        vol.Coerce(int), vol.Range(1, 1000)
                    ),
                }
            ),
            errors=errors,
        )


def _hhmm_ok(value: str) -> bool:
    return valid_hhmm(value)


def list_ids(hass: HomeAssistant, entry_ids: list[str]) -> list[str]:
    """Drop approver devices whose mobile_app entry no longer exists."""
    return [a.entry_id for a in list_approvers(hass, entry_ids)]
