"""Access modes, per-connection unlock and unlock prompts (plan §10.8).

The mode lives in `select.mcpguard_mode` so scenes, automations and the owner set it the Home
Assistant way. Open: profiles apply as written. Locked (default): a connection reaches only
`AI anytime` entities until an approver unlocks it for `approvals.unlock_hours`. Quiet: every
connection is locked and nothing is sent to phones. Unlocks are in memory: a restart re-locks,
and a policy save carries them across its reload (`stash_unlocks` / `restore_unlocks`).
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from homeassistant.core import callback

from .approvals.broker import APPROVED, Prompt
from .const import DOMAIN, MODE_LOCKED, MODE_OPEN, MODE_QUIET, MODES, UNLOCK_COOLDOWN
from .readfilter import sanitize_text

if TYPE_CHECKING:
    from .runtime import Runtime
    from .store import Connection

_LOGGER = logging.getLogger(__name__)

KEPT_UNLOCKS = f"{DOMAIN}_kept_unlocks"
KEPT_TTL = 30  # s: only the reload a save starts may pick the stash up


def is_locked(rt: Runtime, conn: Connection) -> bool:
    if rt.mode == MODE_OPEN:
        return False
    if rt.mode == MODE_QUIET:
        return True
    expiry = rt.unlocked.get(conn.id)
    return expiry is None or expiry <= time.monotonic()


def unlocked_until(rt: Runtime, conn_id: str) -> float | None:
    """Wall-clock end of an unlock window (for display), or None if locked."""
    expiry = rt.unlocked.get(conn_id)
    now = time.monotonic()
    if expiry is None or expiry <= now or rt.mode == MODE_QUIET:
        return None
    return time.time() + (expiry - now)


@callback
def set_mode(rt: Runtime, mode: str, *, source: str, user_id: str | None = None) -> None:
    """Change the mode. Entering Quiet re-locks every connection and withdraws open prompts."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    old = rt.mode
    if mode == old:
        return
    rt.mode = mode
    if mode == MODE_QUIET:
        rt.unlocked.clear()
        for prompt_id in list(rt.unlock_prompts.values()):
            if prompt_id:
                rt.broker.cancel(prompt_id)
        rt.unlock_prompts.clear()
    rt.audit.event("mode_changed", detail={"from": old, "to": mode, "source": source, "user_id": user_id})
    for listener in list(rt.mode_listeners):
        listener()


def _client(rt: Runtime, conn_id: str | None) -> str | None:
    """The connection's display name, so the audit record reads on its own."""
    conn = rt.store.connections.get(conn_id) if conn_id else None
    return conn.client_name if conn else None


@callback
def unlock(rt: Runtime, conn_id: str, *, by: str | None, via: str, hours: int | None = None) -> bool:
    """Open one connection for `hours` (default from policy). Never while Quiet."""
    if rt.mode == MODE_QUIET or rt.policy is None:
        return False
    hours = hours or rt.policy.approvals.unlock_hours
    rt.unlocked[conn_id] = time.monotonic() + hours * 3600
    rt.unlock_cooldown.pop(conn_id, None)
    rt.audit.event(
        "unlocked", connection_id=conn_id, client=_client(rt, conn_id), approver=by, detail={"via": via, "hours": hours}
    )
    _changed(rt)
    return True


@callback
def lock(rt: Runtime, conn_id: str | None, *, by: str | None) -> int:
    """Lock one connection, or every connection when `conn_id` is None. Returns how many were open."""
    now = time.monotonic()
    ids = list(rt.unlocked) if conn_id is None else [conn_id]
    count = sum(1 for i in ids if rt.unlocked.pop(i, 0) > now)
    rt.audit.event(
        "locked",
        connection_id=conn_id,
        client=_client(rt, conn_id),
        approver=by,
        detail={"all": conn_id is None, "count": count},
    )
    _changed(rt)
    return count


@callback
def request_unlock(rt: Runtime, conn: Connection, tool: str) -> None:
    """Ask the approvers to unlock `conn` after the lock blocked a call.

    Only in Locked mode, never for static tokens, at most one open prompt per connection and
    then UNLOCK_COOLDOWN of silence after "Not now" or expiry (B35). The agent's answer never
    says whether a prompt was sent, so it cannot use prompts to probe its profile.
    """
    if rt.mode != MODE_LOCKED or conn.kind == "static" or rt.policy is None:
        return
    now = time.monotonic()
    if rt.unlock_cooldown.get(conn.id, 0) > now:
        return
    if (pid := rt.unlock_prompts.get(conn.id)) is not None:
        prompt = rt.broker.prompts.get(pid)
        if pid == "" or (prompt is not None and prompt.open):
            return
    rt.unlock_prompts[conn.id] = ""  # claimed before the first await: concurrent calls send nothing
    rt.hass.async_create_task(_send_prompt(rt, conn, tool), eager_start=True)


async def _send_prompt(rt: Runtime, conn: Connection, tool: str) -> None:
    assert rt.policy is not None
    hours = rt.policy.approvals.unlock_hours
    name = sanitize_text(conn.client_name, 40)

    def decided(prompt: Prompt) -> None:
        if rt.unlock_prompts.get(conn.id) == prompt.id:
            rt.unlock_prompts.pop(conn.id, None)
        if prompt.state == APPROVED:
            unlock(rt, conn.id, by=prompt.decided_by, via=prompt.decided_via or "phone", hours=hours)
        elif rt.mode == MODE_LOCKED:
            rt.unlock_cooldown[conn.id] = time.monotonic() + UNLOCK_COOLDOWN

    try:
        prompt = await rt.broker.create(
            "unlock",
            f"{name} wants to use Home Assistant",
            f"MCP Guard is locked. Unlock {name} for {hours} h? It tried to use {sanitize_text(tool, 32)}.",
            ttl=rt.policy.approvals.expiry_seconds,
            details_uri="/mcpguard/connections",
            on_decided=decided,
            texts={
                "approve_title": f"Unlock {hours}h",
                "reject_title": "Not now",
                "approved_text": f"{name} unlocked for {hours} h",
                "rejected_text": "Staying locked",
                "cancelled_text": "No longer needed",
            },
        )
    except Exception:
        _LOGGER.exception("Could not send the unlock prompt for %s", conn.id)
        rt.unlock_prompts.pop(conn.id, None)
        return
    if rt.mode != MODE_LOCKED:  # Quiet (or Open) started while the prompt was being sent
        rt.broker.cancel(prompt.id)
        return
    if rt.unlock_prompts.get(conn.id) == "":
        rt.unlock_prompts[conn.id] = prompt.id
    rt.audit.event("unlock_requested", connection_id=conn.id, client=conn.client_name, detail={"tool": tool})


@callback
@callback
def stash_unlocks(rt: Runtime) -> None:
    """Keep open unlock windows and cooldowns for the reload a policy save is about to start.

    An unlock only gets a connection past the lock; the saved policy still decides what it can
    do, so keeping it loosens nothing. End times are kept exactly, so no window grows.
    """
    now = time.monotonic()
    unlocked = {cid: end for cid, end in rt.unlocked.items() if end > now}
    cooldown = {cid: end for cid, end in rt.unlock_cooldown.items() if end > now}
    if unlocked or cooldown:
        rt.hass.data[KEPT_UNLOCKS] = {"at": now, "unlocked": unlocked, "cooldown": cooldown}


@callback
def drop_stash(rt: Runtime) -> None:
    rt.hass.data.pop(KEPT_UNLOCKS, None)


@callback
def restore_unlocks(rt: Runtime) -> None:
    """Re-apply a fresh stash after setup (and after the mode select restored the mode)."""
    kept = rt.hass.data.pop(KEPT_UNLOCKS, None)
    now = time.monotonic()
    if not kept or now - kept["at"] > KEPT_TTL or rt.mode == MODE_QUIET:
        return

    def live(windows: dict[str, float]) -> dict[str, float]:
        return {
            cid: end
            for cid, end in windows.items()
            if end > now and (conn := rt.store.connections.get(cid)) is not None and not conn.revoked
        }

    rt.unlock_cooldown.update(live(kept["cooldown"]))
    if unlocked := live(kept["unlocked"]):
        rt.unlocked.update(unlocked)
        rt.audit.event("unlocks_kept", detail={"via": "policy_save", "connection_ids": sorted(unlocked)})
        _changed(rt)


def _changed(rt: Runtime) -> None:
    for listener in list(rt.mode_listeners):
        listener()
