"""Stateless JSON-RPC handler for MCP over Streamable HTTP (plan §8).

Hand-written on purpose (§17.5, §19.3): HA core ships no `mcp` library.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

from .. import access
from ..const import MAX_RESPONSE_CHARS, MODE_QUIET, NAME, SERVER_INSTRUCTIONS, TEXT, VERSION
from .tools import TOOLS, ToolContext, ToolError, tool_result, visible_tools

if TYPE_CHECKING:
    from ..runtime import Runtime
    from ..store import Connection

_LOGGER = logging.getLogger(__name__)

SUPPORTED_VERSIONS = ("2025-11-25", "2025-06-18")
LATEST = SUPPORTED_VERSIONS[0]

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class JsonRpcError(Exception):
    """An error that must be returned as a JSON-RPC error object."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def error(id_: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def result(id_: Any, value: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id_, "result": value}


def _valid_id(value: Any) -> bool:
    return isinstance(value, (str, int)) and not isinstance(value, bool)


async def handle(rt: Runtime, conn: Connection, msg: Any, source_ip: str | None) -> dict[str, Any] | None:
    """Handle one JSON-RPC message. Returns None for notifications and responses."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return error(None, INVALID_REQUEST, "invalid JSON-RPC request")
    method = msg.get("method")
    if not isinstance(method, str):
        # A client response to a server request; we send none in v1.
        return None if ("result" in msg or "error" in msg) else error(None, INVALID_REQUEST, "missing method")
    if "id" not in msg:
        return None  # notification (notifications/initialized, cancelled, ...): accepted, no response
    id_ = msg["id"]
    if not _valid_id(id_):
        return error(None, INVALID_REQUEST, "invalid id")
    raw_params = msg.get("params")
    if raw_params is None:
        params: dict[str, Any] = {}
    elif not isinstance(raw_params, dict):
        return error(id_, INVALID_PARAMS, "params must be an object")
    else:
        params = raw_params

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_VERSIONS else LATEST
        return result(
            id_,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "mcpguard-ha", "title": NAME, "version": VERSION},
                "instructions": SERVER_INSTRUCTIONS,
            },
        )
    if method == "ping":
        return result(id_, {})
    if method == "tools/list":
        profile = rt.profile(conn.profile)
        tools = visible_tools(profile) if profile else []
        return result(id_, {"tools": [TOOLS[name].describe() for name in tools]})
    if method == "tools/call":
        try:
            return result(id_, await call_tool(rt, conn, params, source_ip))
        except JsonRpcError as err:
            return error(id_, err.code, err.message)
    # Includes `server/discover` (2026-07-28): -32601 makes Claude fall back to
    # `initialize` (M0 C4). Answer it properly only when 2026-07-28 is supported (M6).
    return error(id_, METHOD_NOT_FOUND, "method not found")


def _with_lock_notice(out: dict[str, Any], notice: str) -> dict[str, Any]:
    """§10.8: the same notice on every answer while locked, whatever was asked (no scope oracle)."""
    structured = out.get("structuredContent")
    if not isinstance(structured, dict):
        return out
    return {
        **out,
        "structuredContent": {**structured, "locked": True, "notice": notice},
        "content": [*out.get("content", []), {"type": "text", "text": notice}],
    }


async def call_tool(rt: Runtime, conn: Connection, params: dict[str, Any], source_ip: str | None) -> dict[str, Any]:
    """The §5.3 pipeline for read tools. Policy denials are tool results, not JSON-RPC errors."""
    name = params.get("name")
    raw_args = params.get("arguments")
    args: Any = {} if raw_args is None else raw_args
    profile = rt.profile(conn.profile)
    ctx = ToolContext(rt=rt, conn=conn, profile=profile, source_ip=source_ip)
    try:
        rec = await ctx.begin(str(name)[:64], args, flush=True)
    except Exception:
        _LOGGER.exception("Could not persist pre-action audit record for tool %s", name)
        return tool_result(
            {"decision": "deny", "reason": "audit_unavailable"},
            "Audit storage is unavailable, so the call was not executed.",
            is_error=True,
        )
    if profile is None or rt.policy is None:
        reason = "policy_invalid" if rt.policy is None else "profile_missing"
        ctx.finish(rec, decision="deny", rule=reason, outcome="denied")
        return tool_result({"decision": "deny", "reason": reason}, TEXT["deny"], is_error=True)
    if not isinstance(name, str) or name not in TOOLS or name not in visible_tools(profile):
        ctx.finish(rec, decision="deny", outcome="unknown_tool")
        raise JsonRpcError(INVALID_PARAMS, "unknown tool")
    tool = TOOLS[name]
    if not rt.enabled:
        ctx.finish(rec, decision="deny", rule="kill_switch", outcome="denied")
        return tool_result({"decision": "deny", "reason": "disabled"}, TEXT["disabled"], is_error=True)
    ctx.locked = access.is_locked(rt, conn)
    ctx.quiet = rt.mode == MODE_QUIET
    if ctx.locked:
        rec.detail["locked"] = True
    if not rt.limit_read_conn.hit(conn.id):
        ctx.finish(rec, decision="deny", rule="rate_limit", outcome="rate_limited")
        return tool_result({"decision": "deny", "reason": "rate_limited"}, TEXT["rate_limited"], is_error=True)
    if not isinstance(args, dict):
        ctx.finish(rec, outcome="invalid_arguments")
        return tool_result({"error": "arguments must be an object"}, "Invalid arguments.", is_error=True)
    try:
        clean = tool.validate(args)
    except ToolError as err:
        ctx.finish(rec, outcome="invalid_arguments")
        return tool_result({"error": str(err)}, f"Invalid arguments: {err}", is_error=True)
    except Exception:
        _LOGGER.exception("Validation failed for tool %s", name)
        ctx.finish(rec, outcome="internal_error")
        return tool_result({"error": "internal error"}, "Internal error.", is_error=True)
    try:
        out = await tool.run(ctx, clean, rec)
    except ToolError as err:
        ctx.finish(rec, outcome="error")
        return tool_result({"error": str(err)}, str(err), is_error=True)
    except Exception:
        _LOGGER.exception("Tool %s failed", name)
        ctx.finish(rec, outcome="internal_error")
        return tool_result({"error": "internal error"}, "Internal error.", is_error=True)
    if ctx.lock_blocked:
        rec.detail["lock_blocked"] = True  # the Activity tab's "Locked" badge
        access.request_unlock(rt, conn, name)
    if ctx.locked:
        out = _with_lock_notice(out, TEXT["quiet" if ctx.quiet else "locked"])
    if len(json.dumps(out, default=str)) > MAX_RESPONSE_CHARS:
        ctx.finish(rec, outcome="too_large")
        return tool_result({"error": "result too large"}, "The result is too large; narrow the request.", is_error=True)
    if rec.outcome == "received":
        # Read tools only return what policy lets this profile see, so a completed call is an allow.
        ctx.finish(rec, decision=rec.decision or "allow", outcome="ok")
    return out
