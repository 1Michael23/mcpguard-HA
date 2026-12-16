"""Approval prompts over Companion app actionable notifications (plan §13).

Used for connection consent (§7.6) now, and for `ask`-tier proposals in M4.

The approver is an HA *user*: `mobile_app` fires action events with the
context of the user who registered the app (M0 C7). There is no `delivered`
state: iOS sends no receipts (M0 C7a), so receipts only fill `delivered_to`.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
import contextlib
from dataclasses import dataclass, field
import hashlib
import logging
import secrets
import time
from typing import Any, TypedDict

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import slugify

from ..audit import AuditLog
from ..const import ACTION_PREFIX, DOMAIN, EVENT_ACTION, EVENT_RECEIVED

_LOGGER = logging.getLogger(__name__)

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"
EXPIRED = "expired"
CANCELLED = "cancelled"
VOID = "void"

BACKUP_AFTER = 30  # s: persistent notification if undecided and unconfirmed (§13.1)
CLEAR_AFTER = 10  # s: clear_notification after replacement by tag (§13.7)


@dataclass(frozen=True, slots=True)
class Approver:
    entry_id: str  # mobile_app config entry
    device_name: str
    notify_service: str  # without "notify."
    user_id: str
    os_name: str | None


class PromptTexts(TypedDict, total=False):
    approve_title: str
    reject_title: str
    approved_text: str
    rejected_text: str
    cancelled_text: str


@dataclass
class Prompt:
    id: str
    kind: str  # connect | test | proposal
    title: str
    message: str
    nonce_hash: str
    details_uri: str
    created_at: float = field(default_factory=time.time)
    expires_at: float = 0.0  # monotonic
    state: str = PENDING
    delivered_to: list[str] = field(default_factory=list)
    decided_by: str | None = None
    decided_via: str | None = None  # "phone" | "panel"
    decided_device: str | None = None
    on_decided: Callable[[Prompt], None] | None = None
    approve_title: str = "Approve"
    reject_title: str = "Reject"
    approved_text: str | None = None  # replaces "Approved, done" on the phone
    rejected_text: str = "Rejected"
    cancelled_text: str = "Cancelled by Claude"
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    _timers: list[CALLBACK_TYPE] = field(default_factory=list)

    @property
    def open(self) -> bool:
        return self.state == PENDING and time.monotonic() < self.expires_at

    def bump(self) -> None:
        self.changed.set()
        self.changed = asyncio.Event()

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "title": self.title,
            "message": self.message,
            "state": self.state,
            "created_at": self.created_at,
            "expires_in": max(0, round(self.expires_at - time.monotonic())),
            "delivered_to": list(self.delivered_to),
            "decided_by": self.decided_by,
            "decided_via": self.decided_via,
            "decided_device": self.decided_device,
        }


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def list_approvers(hass: HomeAssistant, entry_ids: list[str]) -> list[Approver]:
    """Approver devices: the selected mobile_app config entries that still exist."""
    wanted = set(entry_ids)
    out = []
    for entry in hass.config_entries.async_entries("mobile_app"):
        if entry.entry_id not in wanted:
            continue
        raw_user_id = entry.data.get("user_id")
        raw_name = entry.data.get("device_name")
        if not isinstance(raw_user_id, str) or not raw_user_id:
            continue
        if not isinstance(raw_name, str) or not raw_name:
            continue
        raw_os = entry.data.get("os_name")
        out.append(
            Approver(
                entry_id=entry.entry_id,
                device_name=raw_name,
                notify_service=f"mobile_app_{slugify(raw_name)}",
                user_id=raw_user_id,
                os_name=raw_os if isinstance(raw_os, str) else None,
            )
        )
    return out


class Broker:
    def __init__(
        self,
        hass: HomeAssistant,
        audit: AuditLog | None,
        *,
        approver_entry_ids: list[str],
        panel_user_ids: list[str] | None = None,
        auth_required: bool = True,
    ) -> None:
        self.hass = hass
        self.audit = audit
        self.approver_entry_ids = list(approver_entry_ids)
        self.panel_user_ids = set(panel_user_ids or [])
        self.auth_required = auth_required
        self.prompts: dict[str, Prompt] = {}
        self._by_nonce: dict[str, str] = {}
        self._used_nonces: set[str] = set()
        self._unsubs: list[CALLBACK_TYPE] = []
        self._clear_timers: set[CALLBACK_TYPE] = set()
        self._stopped = False
        self._listeners: list[Callable[[Prompt], None]] = []

    # ---- approvers ----------------------------------------------------------------

    def approvers(self) -> list[Approver]:
        return list_approvers(self.hass, self.approver_entry_ids)

    def approver_user_ids(self) -> set[str]:
        return {a.user_id for a in self.approvers() if a.user_id}

    # ---- lifecycle ----------------------------------------------------------------

    @callback
    def async_start(self) -> None:
        if self._unsubs:
            return
        self._stopped = False
        self._unsubs.append(self.hass.bus.async_listen(EVENT_ACTION, self._on_action))
        self._unsubs.append(self.hass.bus.async_listen(EVENT_RECEIVED, self._on_received))

    @callback
    def async_stop(self) -> None:
        self._stopped = True
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for cancel in self._clear_timers:
            cancel()
        self._clear_timers.clear()
        for prompt in self.prompts.values():
            for cancel in prompt._timers:
                cancel()
            prompt._timers.clear()
            persistent_notification.async_dismiss(self.hass, f"{DOMAIN}_{prompt.id}")

    @callback
    def subscribe(self, listener: Callable[[Prompt], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def unsubscribe() -> None:
            with contextlib.suppress(ValueError):
                self._listeners.remove(listener)

        return unsubscribe

    def _changed(self, prompt: Prompt) -> None:
        prompt.bump()
        for listener in list(self._listeners):
            try:
                listener(prompt)
            except Exception:
                _LOGGER.exception("Broker listener failed for %s", prompt.id)

    async def create(
        self,
        kind: str,
        title: str,
        message: str,
        *,
        ttl: float,
        details_uri: str = "/mcpguard",
        on_decided: Callable[[Prompt], None] | None = None,
        texts: PromptTexts | None = None,
    ) -> Prompt:
        """Send a prompt. `texts` overrides the button titles and the replacement texts."""
        if self._stopped:
            raise RuntimeError("the approval broker is stopped")
        nonce = base64.b32encode(secrets.token_bytes(16)).decode().rstrip("=")
        prompt = Prompt(
            id="p_" + secrets.token_urlsafe(9),
            kind=kind,
            title=title,
            message=message,
            nonce_hash=_hash(nonce),
            details_uri=details_uri,
            expires_at=time.monotonic() + ttl,
            on_decided=on_decided,
            **(texts or {}),
        )
        self.prompts[prompt.id] = prompt
        self._by_nonce[prompt.nonce_hash] = prompt.id
        prompt._timers.append(async_call_later(self.hass, ttl, callback(lambda _n: self._expire(prompt.id))))
        prompt._timers.append(async_call_later(self.hass, BACKUP_AFTER, callback(lambda _n: self._backup(prompt.id))))
        await self._send(prompt, nonce)
        self._changed(prompt)
        return prompt

    def _payload(self, prompt: Prompt, nonce: str) -> dict[str, Any]:
        """§13.5. Connection requests use MCPGUARD_CONNECT_*; others MCPGUARD_*."""
        verb = "CONNECT_" if prompt.kind == "connect" else ""
        approve: dict[str, Any] = {"action": f"{ACTION_PREFIX}{verb}APPROVE_{nonce}", "title": prompt.approve_title}
        if self.auth_required:
            approve["authenticationRequired"] = True
        return {
            "title": prompt.title,
            "message": prompt.message,
            "data": {
                "tag": f"mcpguard-{prompt.id}",
                "group": "mcpguard",
                "push": {"interruption-level": "time-sensitive"},
                "priority": "high",
                "ttl": 0,
                "channel": "MCP Guard approvals",
                # A plain tap (not a long-press) opens this page instead of the default
                # dashboard, so the request can still be answered there (iOS: url, Android: clickAction).
                "url": prompt.details_uri,
                "clickAction": prompt.details_uri,
                "actions": [
                    approve,
                    {
                        "action": f"{ACTION_PREFIX}{verb}REJECT_{nonce}",
                        "title": prompt.reject_title,
                        "destructive": True,
                    },
                    {"action": "URI", "title": "Details", "uri": prompt.details_uri},
                ],
            },
        }

    async def _send(self, prompt: Prompt, nonce: str) -> None:
        payload = self._payload(prompt, nonce)
        for approver in self.approvers():
            await self._notify(approver, payload)

    async def _notify(self, approver: Approver, payload: dict[str, Any]) -> None:
        if not self.hass.services.has_service("notify", approver.notify_service):
            _LOGGER.warning("Approver device %s has no notify service", approver.device_name)
            return
        try:
            await self.hass.services.async_call("notify", approver.notify_service, payload, blocking=True)
        except Exception:
            _LOGGER.warning("Sending to %s failed", approver.device_name, exc_info=True)

    # ---- decisions ----------------------------------------------------------------

    @callback
    def _decide(self, prompt: Prompt, state: str, *, user_id: str | None, via: str, device: str | None) -> None:
        if prompt.state != PENDING:
            return
        if state not in (APPROVED, REJECTED, EXPIRED, CANCELLED, VOID):
            raise ValueError(f"unknown prompt state {state!r}")
        self._used_nonces.add(prompt.nonce_hash)
        prompt.state = state
        prompt.decided_by = user_id
        prompt.decided_via = via
        prompt.decided_device = device
        for cancel in prompt._timers:
            cancel()
        prompt._timers.clear()
        persistent_notification.async_dismiss(self.hass, f"{DOMAIN}_{prompt.id}")
        if prompt.on_decided:
            try:
                prompt.on_decided(prompt)
            except Exception:
                _LOGGER.exception("Decision handler failed for %s", prompt.id)
        self._changed(prompt)
        if state == APPROVED and prompt.approved_text:
            text = prompt.approved_text
        elif state == APPROVED:
            text = f"Approved on {device}, done" if device else "Approved, done"
        elif state == REJECTED:
            text = prompt.rejected_text
        elif state == EXPIRED:
            text = "Expired, nothing done"
        elif state == VOID:
            text = "Changed before running, nothing done"
        else:
            text = prompt.cancelled_text
        self.hass.async_create_task(self._replace(prompt, text), eager_start=False)

    @callback
    def _on_action(self, event: Event) -> None:
        if self._stopped:
            return
        action = str(event.data.get("action") or "")
        if not action.startswith(ACTION_PREFIX):
            return
        rest = action[len(ACTION_PREFIX) :]
        connect = rest.startswith("CONNECT_")
        verb, _, nonce = rest.removeprefix("CONNECT_").partition("_")
        nonce_hash = _hash(nonce)
        prompt = self.prompts.get(self._by_nonce.get(nonce_hash, ""))
        user_id = event.context.user_id
        checks = {
            "nonce_matches": prompt is not None and (prompt.kind == "connect") == connect,
            "nonce_unused": nonce_hash not in self._used_nonces,
            "user_is_approver": user_id is not None and user_id in self.approver_user_ids(),
            "prompt_open": bool(prompt and prompt.open),
            "verb_known": verb in ("APPROVE", "REJECT"),
        }
        if not all(checks.values()) or prompt is None:
            if self.audit:
                self.audit.event(
                    "approval_rejected_invalid",
                    proposal_id=prompt.id if prompt else None,
                    detail={"failed": [k for k, v in checks.items() if not v], "user_id": user_id},
                )
            return
        device = next((a.device_name for a in self.approvers() if a.user_id == user_id), None)
        self._decide(prompt, APPROVED if verb == "APPROVE" else REJECTED, user_id=user_id, via="phone", device=device)

    @callback
    def _on_received(self, event: Event) -> None:
        if self._stopped:
            return
        tag = event.data.get("tag")
        if not isinstance(tag, str) and isinstance(event.data.get("data"), dict):
            tag = event.data["data"].get("tag")
        if not isinstance(tag, str) or not tag.startswith("mcpguard-"):
            return
        prompt = self.prompts.get(tag.removeprefix("mcpguard-"))
        user_id = event.context.user_id
        if prompt is None or not prompt.open or user_id is None or user_id not in self.approver_user_ids():
            return
        device = next((a.device_name for a in self.approvers() if a.user_id == user_id), None)
        if device is None or device in prompt.delivered_to:
            return
        prompt.delivered_to.append(device)
        self._changed(prompt)

    @callback
    def decide_panel(self, prompt_id: str, approve: bool, user_id: str) -> Prompt | None:
        """Panel fallback (WebSocket, admin only). The user must be a panel or phone approver."""
        if self._stopped:
            return None
        prompt = self.prompts.get(prompt_id)
        if prompt is None or not prompt.open:
            return None
        if user_id not in self.panel_user_ids and user_id not in self.approver_user_ids():
            if self.audit:
                self.audit.event(
                    "approval_rejected_invalid", proposal_id=prompt_id, detail={"via": "panel", "user_id": user_id}
                )
            return None
        self._decide(prompt, APPROVED if approve else REJECTED, user_id=user_id, via="panel", device=None)
        return prompt

    @callback
    def cancel(self, prompt_id: str) -> Prompt | None:
        if self._stopped:
            return None
        prompt = self.prompts.get(prompt_id)
        if prompt is None or not prompt.open:
            return None
        self._decide(prompt, CANCELLED, user_id=None, via="agent", device=None)
        return prompt

    @callback
    def _expire(self, prompt_id: str) -> None:
        prompt = self.prompts.get(prompt_id)
        if prompt is not None and prompt.state == PENDING:
            self._decide(prompt, EXPIRED, user_id=None, via="expiry", device=None)

    @callback
    def _backup(self, prompt_id: str) -> None:
        if self._stopped:
            return
        prompt = self.prompts.get(prompt_id)
        if prompt is None or not prompt.open or prompt.delivered_to:
            return
        persistent_notification.async_create(
            self.hass,
            f"{prompt.message}\n\n[Open MCP Guard]({prompt.details_uri})",
            title=prompt.title,
            notification_id=f"{DOMAIN}_{prompt.id}",
        )

    async def _replace(self, prompt: Prompt, text: str) -> None:
        """§13.7: replace by tag on every approver device, then clear 10 s later."""
        if self._stopped:
            return
        tag = f"mcpguard-{prompt.id}"
        for approver in self.approvers():
            if self._stopped:
                return
            await self._notify(
                approver, {"title": prompt.title, "message": text, "data": {"tag": tag, "group": "mcpguard"}}
            )
        if self._stopped:
            return

        holder: dict[str, CALLBACK_TYPE] = {}

        @callback
        def _clear(_now: Any) -> None:
            if cancel := holder.pop("cancel", None):
                self._clear_timers.discard(cancel)
            if not self._stopped:
                self.hass.async_create_task(self._clear_notifications(tag), eager_start=False)

        holder["cancel"] = async_call_later(self.hass, CLEAR_AFTER, _clear)
        self._clear_timers.add(holder["cancel"])

    async def _clear_notifications(self, tag: str) -> None:
        if self._stopped:
            return
        for approver in self.approvers():
            if self._stopped:
                return
            await self._notify(approver, {"message": "clear_notification", "data": {"tag": tag}})

    async def wait(self, prompt_id: str, seconds: float) -> Prompt | None:
        prompt = self.prompts.get(prompt_id)
        if prompt is None or prompt.state != PENDING or self._stopped:
            return prompt
        if not prompt.open:
            self._expire(prompt.id)
            return prompt
        waiter = prompt.changed
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(waiter.wait(), timeout=seconds)
        return prompt

    def prune(self, keep_seconds: float = 3600) -> None:
        # A prompt whose timer was missed must still expire rather than stay open forever.
        for prompt in list(self.prompts.values()):
            if prompt.state == PENDING and not prompt.open:
                self._expire(prompt.id)
        cutoff = time.time() - keep_seconds
        for pid in [p.id for p in self.prompts.values() if p.state != PENDING and p.created_at < cutoff]:
            prompt = self.prompts.pop(pid)
            self._by_nonce.pop(prompt.nonce_hash, None)
            # The prompt is gone, so a replay cannot match it anyway; bound the set.
            self._used_nonces.discard(prompt.nonce_hash)
