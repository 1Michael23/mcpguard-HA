"""MCP error mapping and audit durability fixes (plan §8.4, §15.2, §18, P6)."""

from __future__ import annotations

from collections import deque
from types import SimpleNamespace
from typing import Any

import pytest

from custom_components.mcpguard.audit import (
    MAX_RECORDS,
    AuditFlushError,
    AuditLog,
    AuditRecord,
    _AuditStore,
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


async def test_audit_store_propagates_write_error() -> None:
    """HA's Store swallows WriteError; the audit store re-raises a distinct error for P6."""
    from unittest.mock import patch

    from homeassistant.helpers.storage import Store
    from homeassistant.util.file import WriteError

    async def fail_write(self: Any, data: Any) -> None:
        raise WriteError("disk full")

    store = object.__new__(_AuditStore)
    with patch.object(Store, "_async_write_data", fail_write), pytest.raises(AuditFlushError, match="disk full"):
        await store._async_write_data({})


def _bare_audit_log() -> AuditLog:
    log = AuditLog.__new__(AuditLog)
    log.records = deque(maxlen=MAX_RECORDS)
    log._listeners = []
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
    log.finish(rec, outcome="ok")
    assert rec.outcome == "ok"
    assert seen == [rec]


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
