"""Approval prompts over Companion app actionable notifications (checks C7, C8).

Everything an approval event carries is recorded, and the plan's §13.6 checks
are evaluated and recorded individually, so the report shows exactly which
assumptions held on real phones.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
import hashlib
import secrets
import base64
import time
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import slugify

from .const import ACTION_PREFIX, APPROVE, EVENTS_TO_OBSERVE, REJECT
from .obs import Observations, now_iso, short_hash

OPEN_STATES = ("sent", "delivered")


@dataclass
class Approver:
    device_name: str
    notify_service: str  # without the "notify." prefix
    user_id: str
    os_name: str | None
    device_id: str | None  # mobile_app's device registry id, if any


@dataclass
class Prompt:
    id: str
    kind: str
    title: str
    message: str
    nonce_hash: str
    expires_at: float
    state: str = "sent"
    created_at: str = field(default_factory=now_iso)
    delivered_to: list[str] = field(default_factory=list)
    decided_by_user: str | None = None
    decided_via: str | None = None
    decided_event: dict[str, Any] | None = None
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    on_decided: Callable[[Prompt], None] | None = None

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "state": self.state,
            "created_at": self.created_at,
            "expires_in_s": max(0, round(self.expires_at - time.monotonic())),
            "delivered_to": self.delivered_to,
            "decided_by_user": self.decided_by_user,
            "decided_via": self.decided_via,
        }

    def _bump(self) -> None:
        self.changed.set()
        self.changed = asyncio.Event()


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class PromptBroker:
    def __init__(
        self,
        hass: HomeAssistant,
        obs: Observations,
        device_names: list[str],
        ttl: int,
        auth_required: bool,
        approver_users: list[str] | None = None,
    ) -> None:
        self.hass = hass
        self.obs = obs
        self.ttl = ttl
        self.auth_required = auth_required
        self.device_names = device_names
        self.approver_users_override = set(approver_users or [])
        self.prompts: dict[str, Prompt] = {}
        self._by_nonce: dict[str, str] = {}
        self._used_nonces: set[str] = set()
        self._unsubs: list[Callable[[], None]] = []

    # ---- approvers -------------------------------------------------------

    def approvers(self) -> list[Approver]:
        """Approvers from mobile_app config entries matching configured devices."""
        wanted = {slugify(n) for n in self.device_names}
        result = []
        for entry in self.hass.config_entries.async_entries("mobile_app"):
            name = entry.data.get("device_name", "")
            service = f"mobile_app_{slugify(name)}"
            if wanted and slugify(name) not in wanted and service not in wanted:
                continue
            result.append(
                Approver(
                    device_name=name,
                    notify_service=service,
                    user_id=entry.data.get("user_id", ""),
                    os_name=entry.data.get("os_name"),
                    device_id=entry.data.get("device_id"),
                )
            )
        return result

    def approver_user_ids(self) -> set[str]:
        if self.approver_users_override:
            return self.approver_users_override
        return {a.user_id for a in self.approvers() if a.user_id}

    # ---- lifecycle -------------------------------------------------------

    @callback
    def async_start(self) -> None:
        for event_type in EVENTS_TO_OBSERVE:
            self._unsubs.append(self.hass.bus.async_listen(event_type, self._on_event))

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    async def create(
        self,
        kind: str,
        title: str,
        message: str,
        on_decided: Callable[[Prompt], None] | None = None,
    ) -> Prompt:
        nonce = base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=")
        prompt = Prompt(
            id="p_" + secrets.token_urlsafe(8),
            kind=kind,
            title=title,
            message=message,
            nonce_hash=_hash(nonce),
            expires_at=time.monotonic() + self.ttl,
            on_decided=on_decided,
        )
        self.prompts[prompt.id] = prompt
        self._by_nonce[prompt.nonce_hash] = prompt.id
        await self._send(prompt, nonce)
        # Must be a @callback: a plain function would run in an executor thread.
        async_call_later(self.hass, self.ttl, callback(lambda _now: self._expire(prompt.id)))
        return prompt

    async def _send(self, prompt: Prompt, nonce: str) -> None:
        approvers = self.approvers()
        if not approvers:
            self.obs.add("prompt.no_approvers", prompt=prompt.id)
        approve: dict[str, Any] = {"action": f"{ACTION_PREFIX}{APPROVE}_{nonce}", "title": "Approve"}
        if self.auth_required:
            approve["authenticationRequired"] = True
        payload = {
            "title": prompt.title,
            "message": prompt.message,
            "data": {
                "tag": f"mcpguard-{prompt.id}",
                "group": "mcpguard",
                "push": {"interruption-level": "time-sensitive"},
                "priority": "high",
                "ttl": 0,
                "channel": "MCP Guard approvals",
                "actions": [
                    approve,
                    {
                        "action": f"{ACTION_PREFIX}{REJECT}_{nonce}",
                        "title": "Reject",
                        "destructive": True,
                    },
                    {"action": "URI", "title": "Details", "uri": "/config/integrations"},
                ],
            },
        }
        for approver in approvers:
            try:
                await self.hass.services.async_call(
                    "notify", approver.notify_service, payload, blocking=True
                )
                result = "ok"
            except Exception as err:  # noqa: BLE001
                result = f"error: {err!r}"
            self.obs.add(
                "prompt.sent",
                prompt=prompt.id,
                prompt_kind=prompt.kind,
                device=approver.device_name,
                os=approver.os_name,
                service=approver.notify_service,
                result=result,
                authentication_required=self.auth_required,
                nonce=short_hash(nonce),
            )

    @callback
    def _expire(self, prompt_id: str) -> None:
        prompt = self.prompts.get(prompt_id)
        if prompt and prompt.state in OPEN_STATES:
            prompt.state = "expired"
            prompt._bump()
            self.obs.add("prompt.expired", prompt=prompt.id)
            self.hass.async_create_task(self._replace(prompt, "Expired, nothing done"))

    # ---- events ----------------------------------------------------------

    @callback
    def _on_event(self, event: Event) -> None:
        data = dict(event.data)
        ctx = event.context
        owners = [a.device_name for a in self.approvers() if a.user_id == ctx.user_id]
        record: dict[str, Any] = {
            "event_type": event.event_type,
            "origin": str(event.origin),
            "time_fired": event.time_fired.isoformat(),
            "context": {"id": ctx.id, "user_id": ctx.user_id, "parent_id": ctx.parent_id},
            "context_user_owns_devices": owners,
            "data_keys": sorted(data),
            "data": _scrub_event_data(data),
        }
        action = str(data.get("action") or data.get("actionName") or "")
        if event.event_type == "mobile_app_notification_received":
            tag = _find_tag(data)
            prompt = self._prompt_for_tag(tag)
            if prompt and prompt.state == "sent":
                prompt.state = "delivered"
                prompt._bump()
            record["matched_prompt"] = prompt.id if prompt else None
            self.obs.add("event.received", **record)
            return
        if not action.startswith(ACTION_PREFIX):
            self.obs.add("event.other", **record)
            return

        verb, _, nonce = action[len(ACTION_PREFIX) :].partition("_")
        nonce_hash = _hash(nonce)
        prompt_id = self._by_nonce.get(nonce_hash)
        prompt = self.prompts.get(prompt_id) if prompt_id else None
        checks = {
            "1_nonce_matches_prompt": prompt is not None,
            "2_nonce_unused": nonce_hash not in self._used_nonces,
            "3_context_user_is_approver": ctx.user_id in self.approver_user_ids(),
            "4_prompt_open_not_expired": bool(
                prompt and prompt.state in OPEN_STATES and time.monotonic() < prompt.expires_at
            ),
        }
        accepted = all(checks.values()) and verb in (APPROVE, REJECT)
        record.update(
            verb=verb,
            nonce=short_hash(nonce),
            prompt=prompt.id if prompt else None,
            checks=checks,
            accepted=accepted,
        )
        self.obs.add("event.action", **record)
        if not accepted or prompt is None:
            return
        self._used_nonces.add(nonce_hash)
        prompt.state = "approved" if verb == APPROVE else "rejected"
        prompt.decided_by_user = ctx.user_id
        prompt.decided_via = ", ".join(owners) or None
        prompt.decided_event = record
        prompt._bump()
        if prompt.on_decided:
            prompt.on_decided(prompt)
        text = (
            f"Approved on {prompt.decided_via or 'a device'}"
            if verb == APPROVE
            else "Rejected"
        )
        self.hass.async_create_task(self._replace(prompt, text))

    def _prompt_for_tag(self, tag: str | None) -> Prompt | None:
        if not tag or not tag.startswith("mcpguard-"):
            return None
        return self.prompts.get(tag.removeprefix("mcpguard-"))

    async def _replace(self, prompt: Prompt, text: str) -> None:
        """Replace the prompt by tag, then clear it 10 s later (plan §13.7)."""
        tag = f"mcpguard-{prompt.id}"
        replacement = {"title": prompt.title, "message": text, "data": {"tag": tag, "group": "mcpguard"}}
        for approver in self.approvers():
            await self._notify(approver, prompt, "replace", replacement)

        async def _clear(_now: Any) -> None:
            for approver in self.approvers():
                await self._notify(
                    approver, prompt, "clear", {"message": "clear_notification", "data": {"tag": tag}}
                )

        async_call_later(self.hass, 10, _clear)

    async def _notify(self, approver: Approver, prompt: Prompt, step: str, payload: dict[str, Any]) -> None:
        try:
            await self.hass.services.async_call("notify", approver.notify_service, payload, blocking=True)
            result = "ok"
        except Exception as err:  # noqa: BLE001
            result = f"error: {err!r}"
        self.obs.add(f"prompt.{step}", prompt=prompt.id, device=approver.device_name, result=result)

    async def wait(self, prompt_id: str, seconds: float) -> Prompt | None:
        prompt = self.prompts.get(prompt_id)
        if prompt is None or prompt.state not in OPEN_STATES:
            return prompt
        try:
            await asyncio.wait_for(prompt.changed.wait(), timeout=seconds)
        except TimeoutError:
            pass
        return prompt


def _find_tag(data: dict[str, Any]) -> str | None:
    if isinstance(data.get("tag"), str):
        return data["tag"]
    inner = data.get("data")
    if isinstance(inner, dict) and isinstance(inner.get("tag"), str):
        return inner["tag"]
    return None


def _scrub_event_data(data: dict[str, Any]) -> dict[str, Any]:
    """Keep event data for the report, but hash anything that holds a nonce."""
    out: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, str) and ACTION_PREFIX in value:
            head, _, nonce = value.rpartition("_")
            out[key] = f"{head}_{short_hash(nonce)}"
        elif isinstance(value, (dict, list)):
            out[key] = _scrub_nested(value)
        else:
            out[key] = value
    return out


def _scrub_nested(value: Any) -> Any:
    if isinstance(value, dict):
        return _scrub_event_data(value)
    if isinstance(value, list):
        return [_scrub_nested(v) for v in value]
    return value
