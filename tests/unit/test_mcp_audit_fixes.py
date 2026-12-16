"""MCP error mapping and audit durability fixes (plan §8.4, §15.2, §18, P6)."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.mcpguard.audit import (
    MAX_RECORDS,
    AuditFlushError,
    AuditLog,
    AuditRecord,
    _append_lines,
    _AuditFile,
    _read_lines,
    redact_args,
)
from custom_components.mcpguard.const import TEXT
from custom_components.mcpguard.mcp import protocol
from custom_components.mcpguard.policy.engine import Policy, Profile


class FakeAudit:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []
        self.flush_flags: list[bool] = []

    async def begin(self, rec: AuditRecord, *, flush: bool = False) -> AuditRecord:
        self.flush_flags.append(flush)
        self.records.append(rec)
        return rec

    def finish(self, rec: AuditRecord, **changes: Any) -> None:
        for key, value in changes.items():
            setattr(rec, key, value)


class FakeRuntime:
    def __init__(self, policy: Policy | None) -> None:
        self.policy = policy
        self.audit = FakeAudit()
        self.enabled = True
        self.mode = "open"
        self.limit_read_conn = SimpleNamespace(hit=lambda _key: True)

    def profile(self, name: str) -> Profile | None:
        if self.policy is None:
            return None
        return self.policy.profiles.get(name)


def _policy(tools: frozenset[str] | None = None) -> Policy:
    return Policy(
        profiles={"p": Profile(name="p", tools=tools)},
        never_labels=frozenset({"ai_never"}),
    )


def _conn(profile: str = "p") -> Any:
    return SimpleNamespace(id="c_1", client_name="Claude chat", profile=profile, kind="oauth")


async def _call(rt: FakeRuntime, name: str, profile: str = "p") -> dict[str, Any]:
    msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}
    response = await protocol.handle(rt, _conn(profile), msg, None)
    assert response is not None
    return response


@pytest.mark.parametrize("name", ["does_not_exist", "list_entities"])
async def test_unknown_and_hidden_tool_are_jsonrpc_invalid_params(name: str) -> None:
    """§8.4: unknown tools, including ones hidden from the profile, are -32602."""
    rt = FakeRuntime(_policy(frozenset({"whoami"})))
    response = await _call(rt, name)
    assert response["error"] == {"code": -32602, "message": "unknown tool"}
    assert "result" not in response
    assert rt.audit.flush_flags == [True]
    assert [(r.tool, r.decision, r.outcome) for r in rt.audit.records] == [(name, "deny", "unknown_tool")]


async def test_policy_invalid_denies_as_tool_result() -> None:
    """§18/I8: invalid policy denies every call instead of looking like an unknown tool."""
    rt = FakeRuntime(None)
    response = await _call(rt, "whoami")
    assert "error" not in response
    result = response["result"]
    assert result["isError"] is True
    assert result["structuredContent"] == {"decision": "deny", "reason": "policy_invalid"}
    assert result["content"][0]["text"] == TEXT["deny"]
    assert [(r.tool, r.decision, r.outcome) for r in rt.audit.records] == [("whoami", "deny", "denied")]


async def test_missing_profile_denies_as_tool_result() -> None:
    rt = FakeRuntime(_policy())
    response = await _call(rt, "whoami", profile="removed")
    assert "error" not in response
    result = response["result"]
    assert result["isError"] is True
    assert result["structuredContent"] == {"decision": "deny", "reason": "profile_missing"}
    assert result["content"][0]["text"] == TEXT["deny"]


async def test_non_object_params_is_invalid_params() -> None:
    rt = FakeRuntime(_policy(frozenset({"whoami"})))
    msg = {"jsonrpc": "2.0", "id": 7, "method": "ping", "params": []}
    response = await protocol.handle(rt, _conn(), msg, None)
    assert response == {"jsonrpc": "2.0", "id": 7, "error": {"code": -32602, "message": "params must be an object"}}


@pytest.mark.parametrize("arguments", [[], "", 0, False])
async def test_non_object_arguments_is_invalid_arguments(arguments: Any) -> None:
    rt = FakeRuntime(_policy(frozenset({"whoami"})))
    msg = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "whoami", "arguments": arguments},
    }
    response = await protocol.handle(rt, _conn(), msg, None)
    assert response is not None
    result = response["result"]
    assert result["isError"] is True
    assert result["structuredContent"] == {"error": "arguments must be an object"}
    assert [(r.tool, r.outcome) for r in rt.audit.records] == [("whoami", "invalid_arguments")]


def test_audit_lines_round_trip_and_repair_torn_tail(tmp_path: Path) -> None:
    path = str(tmp_path / "audit.jsonl")
    _append_lines(path, '{"id": "a_1"}\n{"id": "a_2"}\n')
    with open(path, "a", encoding="utf-8") as fdesc:
        fdesc.write('{"id": "a_3", "trunc')  # crash mid-append
    assert _read_lines(path) == [{"id": "a_1"}, {"id": "a_2"}]
    assert Path(path).read_text(encoding="utf-8") == '{"id": "a_1"}\n{"id": "a_2"}\n'
    _append_lines(path, '{"id": "a_4"}\n')
    assert [raw["id"] for raw in _read_lines(path)] == ["a_1", "a_2", "a_4"]


async def test_audit_file_propagates_write_error(tmp_path: Path) -> None:
    """P6: write errors must reach the caller as AuditFlushError."""

    async def run_in_executor(func: Any, *args: Any) -> Any:
        return func(*args)

    hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda *parts: str(tmp_path)),  # a directory: opening it for append fails
        async_add_executor_job=run_in_executor,
    )
    with pytest.raises(AuditFlushError):
        await _AuditFile(hass).async_append("{}\n")


async def test_audit_log_appends_lines_dedupes_on_reload_and_compacts(hass: HomeAssistant) -> None:
    log = AuditLog(hass)
    await log.async_load()
    rec = AuditRecord(tool="whoami")
    await log.begin(rec, flush=True)  # pre-action line is on disk immediately
    log.finish(rec, decision="allow", outcome="ok")
    await log.async_flush()
    path = hass.config.path(".storage", "mcpguard.audit")
    lines = [raw for raw in Path(path).read_text(encoding="utf-8").splitlines() if raw]
    assert len(lines) == 2
    assert '"outcome":"received"' in lines[0]
    assert '"outcome":"ok"' in lines[1]

    reloaded = AuditLog(hass)
    await reloaded.async_load()
    assert [(r.id, r.outcome) for r in reloaded.records] == [(rec.id, "ok")]

    # A follow-up event only appends one line; compaction rewrites the buffer alone.
    reloaded._file_records = MAX_RECORDS * 2  # force the compaction threshold
    reloaded.event("connection_created", connection_id="c_1")
    await reloaded.async_flush()
    compacted = [raw for raw in Path(path).read_text(encoding="utf-8").splitlines() if raw]
    assert len(compacted) == len(reloaded.records) == 2


class _Bus:
    def __init__(self) -> None:
        self.fired: list[tuple[str, dict[str, Any]]] = []

    def async_fire(self, event_type: str, event_data: dict[str, Any]) -> None:
        self.fired.append((event_type, event_data))


def _bare_audit_log() -> AuditLog:
    log = AuditLog.__new__(AuditLog)
    log.records = deque(maxlen=MAX_RECORDS)
    log._pending = deque()
    log._token = 0
    log._listeners = []
    log.hass = SimpleNamespace(bus=_Bus())
    return log


async def test_begin_flush_failure_propagates_and_marks_record(monkeypatch: pytest.MonkeyPatch) -> None:
    log = _bare_audit_log()

    async def fail() -> None:
        raise OSError("disk full")

    monkeypatch.setattr(log, "async_flush", fail)
    rec = AuditRecord(tool="get_state")
    with pytest.raises(OSError, match="disk full"):
        await log.begin(rec, flush=True)
    assert log.records[-1] is rec
    assert (rec.decision, rec.rule, rec.outcome) == ("deny", "audit_unavailable", "audit_unavailable")
    # The deny still reaches automations (the decision bus event).
    assert [(t, d["decision"], d["rule"]) for t, d in log.hass.bus.fired] == [
        ("mcpguard_decision", "deny", "audit_unavailable")
    ]


def test_finish_survives_schedule_and_listener_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    log = _bare_audit_log()
    seen: list[AuditRecord] = []

    def fail_schedule() -> None:
        raise RuntimeError("timer failed")

    def bad_listener(_rec: AuditRecord) -> None:
        raise RuntimeError("listener failed")

    monkeypatch.setattr(log, "_schedule", fail_schedule)
    log._listeners = [bad_listener, seen.append]
    rec = AuditRecord(tool="get_state")
    log.finish(rec, decision="allow", outcome="ok")
    assert rec.outcome == "ok"
    assert seen == [rec]
    # The decision bus event fires even though a listener and the schedule save failed.
    assert [(t, d["decision"]) for t, d in log.hass.bus.fired] == [("mcpguard_decision", "allow")]


async def test_event_and_begin_survive_schedule_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    log = _bare_audit_log()

    def fail_schedule() -> None:
        raise RuntimeError("timer failed")

    monkeypatch.setattr(log, "_schedule", fail_schedule)
    event = log.event("connection_created", connection_id="c_1")
    assert log.records[-1] is event
    rec = AuditRecord(tool="whoami")
    assert await log.begin(rec, flush=False) is rec
    assert log.records[-1] is rec


def test_redact_args_caps_depth_and_truncates() -> None:
    nested: Any = "leaf"
    for _ in range(1000):
        nested = [nested]
    redacted = redact_args(nested)
    depth = 0
    node = redacted
    while isinstance(node, list):
        depth += 1
        node = node[0]
    assert depth <= 8
    assert node == "…[truncated]"
    long_text = "x" * 500
    assert redact_args(long_text) == "x" * 200 + "…[truncated]"


def test_query_limit_zero_returns_empty() -> None:
    log = _bare_audit_log()
    log.records.append(AuditRecord(tool="whoami", outcome="ok"))
    assert log.query(limit=0) == []
    assert len(log.query(limit=1)) == 1
