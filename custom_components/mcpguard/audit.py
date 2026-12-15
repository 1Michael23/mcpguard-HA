"""Audit records: a persisted ring buffer plus one JSON log line each (plan §15).

P6: every tool call produces exactly one record, written before any side effect.
Records for read-only calls are saved with a short debounce; callers about to
act on Home Assistant pass `flush=True` so the record is on disk first.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
import json
import logging
import secrets
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import json as json_util
from homeassistant.util.file import WriteError

from .const import DOMAIN

AUDIT_LOGGER = logging.getLogger(f"custom_components.{DOMAIN}.audit")
_LOGGER = logging.getLogger(__name__)
STORAGE_KEY = f"{DOMAIN}.audit"
STORAGE_VERSION = 1
MAX_RECORDS = 10_000
MAX_ARG_TEXT = 200
MAX_ARG_DEPTH = 8


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _redact_args(value: Any, depth: int) -> Any:
    if depth >= MAX_ARG_DEPTH:
        return "…[truncated]"
    if isinstance(value, str):
        return value if len(value) <= MAX_ARG_TEXT else value[:MAX_ARG_TEXT] + "…[truncated]"
    if isinstance(value, dict):
        return {str(k)[:64]: _redact_args(v, depth + 1) for k, v in list(value.items())[:50]}
    if isinstance(value, list):
        return [_redact_args(v, depth + 1) for v in value[:50]]
    return value


def redact_args(value: Any) -> Any:
    """§15.1: free-text fields over 200 characters are truncated and marked."""
    return _redact_args(value, 0)


# Most distinct values per filter menu (audit facets).
FACET_LIMIT = 50


@dataclass
class AuditRecord:
    id: str = field(default_factory=lambda: "a_" + secrets.token_urlsafe(9))
    ts: str = field(default_factory=_now)
    event: str = "tool_call"  # tool_call | connection_* | approval_* | auth_*
    connection_id: str | None = None
    client: str | None = None
    profile: str | None = None
    tool: str | None = None
    args: Any = None
    resolved_entities: list[str] = field(default_factory=list)
    decision: str | None = None
    rule: str | None = None
    proposal_id: str | None = None
    approver: str | None = None
    outcome: str = "received"
    ha_result: Any = None
    idempotency_key: str | None = None
    duration_ms: int | None = None
    source_ip: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


class AuditFlushError(RuntimeError):
    """Persisting audit records failed."""


class _AuditStore(Store[dict[str, Any]]):
    """HA's Store logs write errors; P6 requires them to reach the caller."""

    async def _async_write_data(self, data: dict[str, Any]) -> None:
        try:
            await super()._async_write_data(data)
        except (json_util.SerializationError, WriteError) as err:
            raise AuditFlushError(str(err)) from err


class AuditLog:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = _AuditStore(hass, STORAGE_VERSION, STORAGE_KEY, private=True)
        self.records: deque[AuditRecord] = deque(maxlen=MAX_RECORDS)
        self._listeners: list[Any] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        if not isinstance(data, dict):
            return
        raw_records = data.get("records", [])
        if not isinstance(raw_records, list):
            return
        for raw in raw_records[-MAX_RECORDS:]:
            try:
                self.records.append(AuditRecord(**raw))
            except TypeError:
                continue  # unknown shape from a future version: skip rather than fail setup

    def _data(self) -> dict[str, Any]:
        return {"records": [asdict(r) for r in self.records]}

    async def async_flush(self) -> None:
        await self._store.async_save(self._data())

    async def async_remove(self) -> None:
        self.records.clear()
        await self._store.async_remove()

    @callback
    def _schedule(self) -> None:
        self._store.async_delay_save(self._data, 2)

    @callback
    def _schedule_safe(self) -> None:
        try:
            self._schedule()
        except Exception:
            _LOGGER.exception("Could not schedule audit save")

    @callback
    def subscribe(self, listener: Any) -> Any:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _emit(self, rec: AuditRecord) -> None:
        try:
            AUDIT_LOGGER.info(json.dumps(asdict(rec), default=str, separators=(",", ":")))
        except Exception:
            _LOGGER.exception("Could not write audit log line for record %s", rec.id)
        for listener in list(self._listeners):
            try:
                listener(rec)
            except Exception:
                _LOGGER.exception("Audit listener failed for record %s", rec.id)

    async def begin(self, rec: AuditRecord, *, flush: bool = False) -> AuditRecord:
        """Write the pre-action record (status `received`). Raises if the flush fails."""
        rec.args = redact_args(rec.args)
        self.records.append(rec)
        if flush:
            try:
                await self.async_flush()
            except Exception:
                rec.decision = "deny"
                rec.rule = "audit_unavailable"
                rec.outcome = "audit_unavailable"
                self._emit(rec)
                raise
        else:
            self._schedule_safe()
        return rec

    @callback
    def finish(self, rec: AuditRecord, **changes: Any) -> None:
        """Update the record with the outcome and emit the log line."""
        for key, value in changes.items():
            setattr(rec, key, value)
        self._emit(rec)
        self._schedule_safe()

    @callback
    def event(self, event: str, **fields: Any) -> AuditRecord:
        """A non-tool record (connection changes, approval events, auth failures)."""
        detail = fields.pop("detail", {})
        rec = AuditRecord(event=event, outcome=fields.pop("outcome", event), detail=redact_args(detail), **fields)
        self.records.append(rec)
        self._schedule_safe()
        self._emit(rec)
        return rec

    def facets(self) -> dict[str, list[str]]:
        """Distinct clients and tools in the buffer, for filter menus.

        Unknown-tool calls record the name the agent sent, so cap each list: junk names must not
        flood the panel.
        """
        clients = {rec.client for rec in self.records if rec.client}
        tools = {rec.tool for rec in self.records if rec.tool}
        return {"clients": sorted(clients)[:FACET_LIMIT], "tools": sorted(tools)[:FACET_LIMIT]}

    def query(
        self,
        *,
        since: str | None = None,
        until: str | None = None,
        client: str | None = None,
        decision: str | None = None,
        tool: str | None = None,
        entity_id: str | None = None,
        entity_match: Callable[[str], bool] | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Newest first. `entity_match` keeps records that touched at least one matching entity."""
        if limit <= 0:
            return []
        out: list[dict[str, Any]] = []
        for rec in reversed(self.records):
            if since and rec.ts < since:
                continue
            if until and rec.ts > until:
                continue
            if client and rec.client != client:
                continue
            if decision and rec.decision != decision:
                continue
            if tool and rec.tool != tool:
                continue
            if entity_id and entity_id not in rec.resolved_entities:
                continue
            if entity_match is not None and not any(entity_match(e) for e in rec.resolved_entities):
                continue
            out.append(asdict(rec))
            if len(out) >= limit:
                break
        return out
