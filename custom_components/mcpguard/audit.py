"""Audit records: an appended JSON-lines file plus one JSON log line each (plan §15).

P6: every tool call produces exactly one record, written before any side effect.
Records for read-only calls are saved with a short debounce; callers about to
act on Home Assistant pass `flush=True` so the record is on disk first.

The file holds one record per line and writes append: flushing a tool call only
adds its lines instead of rewriting the whole ring buffer. A record is appended
again when it is finished (the pre-action line carries status `received`; the
loader keeps the last line per record id). The file is rewritten atomically, and
so kept near the ring size, only when it has grown to twice the ring size.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
import json
import logging
import os
import secrets
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.debounce import Debouncer
from homeassistant.util.file import WriteError, write_utf8_file_atomic

from .const import DOMAIN

AUDIT_LOGGER = logging.getLogger(f"custom_components.{DOMAIN}.audit")
_LOGGER = logging.getLogger(__name__)
STORAGE_KEY = f"{DOMAIN}.audit"
MAX_RECORDS = 10_000
SAVE_DELAY = 2
MAX_ARG_TEXT = 200
MAX_ARG_DEPTH = 8


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def redact_args(value: Any, depth: int = 0) -> Any:
    """§15.1: free-text fields over 200 characters are truncated and marked."""
    if depth >= MAX_ARG_DEPTH:
        return "…[truncated]"
    if isinstance(value, str):
        return value if len(value) <= MAX_ARG_TEXT else value[:MAX_ARG_TEXT] + "…[truncated]"
    if isinstance(value, dict):
        return {str(k)[:64]: redact_args(v, depth + 1) for k, v in list(value.items())[:50]}
    if isinstance(value, list):
        return [redact_args(v, depth + 1) for v in value[:50]]
    return value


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


def _dump_record(rec: AuditRecord) -> str:
    return json.dumps(asdict(rec), default=str, separators=(",", ":")) + "\n"


def _ensure_parent(path: str) -> None:
    if parent := os.path.dirname(path):
        os.makedirs(parent, exist_ok=True)


def _append_lines(path: str, text: str) -> None:
    _ensure_parent(path)
    with open(path, "a", encoding="utf-8") as fdesc:
        fdesc.write(text)
        fdesc.flush()
        os.fsync(fdesc.fileno())


def _replace_lines(path: str, text: str) -> None:
    _ensure_parent(path)
    write_utf8_file_atomic(path, text, private=True)


def _read_lines(path: str) -> list[dict[str, Any]]:
    """Parse the JSON-lines file; a torn last line (crash mid-append) is dropped and truncated."""
    try:
        with open(path, encoding="utf-8") as fdesc:
            text = fdesc.read()
    except FileNotFoundError:
        return []
    records: list[dict[str, Any]] = []
    good_end = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped:
            try:
                raw = json.loads(stripped)
            except ValueError:
                break  # torn tail: stop at the last complete line
            if isinstance(raw, dict):
                records.append(raw)
        good_end += len(line)
    if good_end < len(text):
        with open(path, "r+", encoding="utf-8") as fdesc:
            fdesc.truncate(good_end)
    return records


class _AuditFile:
    """The audit JSON-lines file.

    Deliberately not an HA Store: Store rewrites the whole payload under a JSON
    envelope, while P6 needs every flushed record appended cheaply. Writes are
    fsynced like Store's atomic writes; a compacted file is replaced atomically.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.path = hass.config.path(".storage", STORAGE_KEY)

    async def async_load(self) -> list[dict[str, Any]]:
        try:
            return await self.hass.async_add_executor_job(_read_lines, self.path)
        except OSError:
            _LOGGER.exception("Could not read MCP Guard audit log")
            return []

    async def async_append(self, text: str) -> None:
        """P6: write errors must reach the caller."""
        try:
            await self.hass.async_add_executor_job(_append_lines, self.path, text)
        except OSError as err:
            raise AuditFlushError(str(err)) from err

    async def async_replace(self, text: str) -> None:
        try:
            await self.hass.async_add_executor_job(_replace_lines, self.path, text)
        except WriteError as err:
            raise AuditFlushError(str(err)) from err

    async def async_remove(self) -> None:
        with suppress(FileNotFoundError):
            await self.hass.async_add_executor_job(os.remove, self.path)


class AuditLog:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._file = _AuditFile(hass)
        self.records: deque[AuditRecord] = deque(maxlen=MAX_RECORDS)
        self._pending: deque[tuple[int, str]] = deque()
        self._token = 0
        self._file_records = 0
        self._write_lock = asyncio.Lock()
        self._listeners: list[Any] = []
        self._debouncer = Debouncer(hass, _LOGGER, cooldown=SAVE_DELAY, immediate=False, function=self._write_pending)

    async def async_load(self) -> None:
        raw_records = await self._file.async_load()
        by_id: dict[str, AuditRecord] = {}
        for raw in raw_records:
            with suppress(TypeError):  # unknown shape from a future version: skip rather than fail setup
                rec = AuditRecord(**raw)
                by_id[rec.id] = rec  # the last line for an id is its final state
        self.records.extend(list(by_id.values())[-MAX_RECORDS:])
        self._file_records = len(raw_records)

    def _enqueue(self, rec: AuditRecord) -> None:
        self._token += 1
        self._pending.append((self._token, _dump_record(rec)))

    async def _write_pending(self) -> None:
        async with self._write_lock:
            if not self._pending:
                return
            snapshot = list(self._pending)
            tokens = {token for token, _ in snapshot}
            await self._file.async_append("".join(line for _, line in snapshot))
            while self._pending and self._pending[0][0] in tokens:
                self._pending.popleft()
            self._file_records += len(snapshot)
            if self._file_records >= MAX_RECORDS * 2:
                await self._compact()

    async def _compact(self) -> None:
        buffer = list(self.records)
        try:
            await self._file.async_replace("".join(_dump_record(rec) for rec in buffer))
        except AuditFlushError:
            # The append already succeeded, so P6 holds; the file just keeps growing until the next attempt.
            _LOGGER.warning("Could not compact the MCP Guard audit log")
            return
        self._file_records = len(buffer)

    async def async_flush(self) -> None:
        await self._write_pending()

    async def async_remove(self) -> None:
        self.records.clear()
        self._pending.clear()
        self._file_records = 0
        await self._file.async_remove()

    @callback
    def _schedule(self) -> None:
        if self._pending:
            self._debouncer.async_schedule_call()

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
            AUDIT_LOGGER.info(_dump_record(rec).removesuffix("\n"))
        except Exception:
            _LOGGER.exception("Could not write audit log line for record %s", rec.id)
        for listener in list(self._listeners):
            try:
                listener(rec)
            except Exception:
                _LOGGER.exception("Audit listener failed for record %s", rec.id)

    @callback
    def _fire_decision(self, rec: AuditRecord) -> None:
        """§14.6: tell automations and the logbook once a tool call has a decision.

        Only the record's public fields leave the audit log: never arguments,
        detail or the source IP.
        """
        if rec.event != "tool_call" or not rec.decision:
            return
        self.hass.bus.async_fire(
            f"{DOMAIN}_decision",
            {
                "record_id": rec.id,
                "time": rec.ts,
                "connection_id": rec.connection_id,
                "client": rec.client,
                "profile": rec.profile,
                "tool": rec.tool,
                "decision": rec.decision,
                "rule": rec.rule,
                "outcome": rec.outcome,
                "proposal_id": rec.proposal_id,
                "entities": list(rec.resolved_entities),
            },
        )

    async def begin(self, rec: AuditRecord, *, flush: bool = False) -> AuditRecord:
        """Write the pre-action record (status `received`). Raises if the flush fails."""
        rec.args = redact_args(rec.args)
        self.records.append(rec)
        self._enqueue(rec)
        if not flush:
            self._schedule_safe()
            return rec
        try:
            await self.async_flush()
        except Exception:
            rec.decision, rec.rule, rec.outcome = "deny", "audit_unavailable", "audit_unavailable"
            self._enqueue(rec)
            self._emit(rec)
            self._fire_decision(rec)
            raise
        return rec

    @callback
    def finish(self, rec: AuditRecord, **changes: Any) -> None:
        """Update the record with the outcome and emit the log line."""
        for key, value in changes.items():
            setattr(rec, key, value)
        self._enqueue(rec)
        self._emit(rec)
        self._fire_decision(rec)
        self._schedule_safe()

    @callback
    def event(self, event: str, **fields: Any) -> AuditRecord:
        """A non-tool record (connection changes, approval events, auth failures)."""
        detail = fields.pop("detail", {})
        rec = AuditRecord(event=event, outcome=fields.pop("outcome", event), detail=redact_args(detail), **fields)
        self.records.append(rec)
        self._enqueue(rec)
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
            if (
                (since and rec.ts < since)
                or (until and rec.ts > until)
                or (client and rec.client != client)
                or (decision and rec.decision != decision)
                or (tool and rec.tool != tool)
                or (entity_id and entity_id not in rec.resolved_entities)
                or (entity_match is not None and not any(entity_match(e) for e in rec.resolved_entities))
            ):
                continue
            out.append(asdict(rec))
            if len(out) >= limit:
                break
        return out
