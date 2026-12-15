"""The MCP endpoint: Streamable HTTP, POST only, single JSON responses (plan §8.1).

Authentication failures are *returned* as 401, never raised (§17.1, M0 C6), and
never limited by IP: hosted Claude clients share and rotate addresses (M0 C9).
HA session tokens are not MCP Guard tokens, so they fail here like any other.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from aiohttp import web

from homeassistant.components.http import HomeAssistantView

from ..const import MAX_BODY, MCP_PATH, TEXT
from ..mcp import protocol
from .oauth import NO_STORE, client_ip, runtime_of

_LOGGER = logging.getLogger(__name__)


def _json(payload: dict[str, Any], *, status: int = 200, headers: dict[str, str] | None = None) -> web.Response:
    return web.json_response(payload, status=status, headers={**NO_STORE, **(headers or {})})


def _empty(*, status: int, headers: dict[str, str] | None = None) -> web.Response:
    return web.Response(status=status, headers={**NO_STORE, **(headers or {})})


def _unauthorized(resource_metadata: str, error: str | None = None) -> web.Response:
    challenge = f'Bearer resource_metadata="{resource_metadata}"'
    if error:
        challenge += f', error="{error}"'
    return _json({"error": "unauthorized"}, status=401, headers={"WWW-Authenticate": challenge})


class McpView(HomeAssistantView):
    url = MCP_PATH
    name = "api:mcpguard:mcp"
    requires_auth = False
    cors_allowed = True

    @staticmethod
    def _method_not_allowed(request: web.Request) -> web.Response:
        if runtime_of(request) is None:
            return _empty(status=404)
        return _empty(status=405, headers={"Allow": "POST"})

    async def get(self, request: web.Request) -> web.Response:
        # No SSE stream in v1.
        return self._method_not_allowed(request)

    async def delete(self, request: web.Request) -> web.Response:
        return self._method_not_allowed(request)

    async def put(self, request: web.Request) -> web.Response:
        return self._method_not_allowed(request)

    async def patch(self, request: web.Request) -> web.Response:
        return self._method_not_allowed(request)

    async def head(self, request: web.Request) -> web.Response:
        return self._method_not_allowed(request)

    async def post(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return _empty(status=404)

        auth = request.headers.get("Authorization", "")
        scheme, _, token = auth.partition(" ")
        conn = rt.store.authenticate(token.strip()) if scheme.lower() == "bearer" and token else None
        if conn is None:
            if not rt.failed_auth.hit("all"):
                rt.notice(
                    "failed_auth",
                    "MCP Guard: many failed connections",
                    "More than 100 requests with missing or invalid tokens in 10 minutes. "
                    "Nothing was blocked; check Activity in the MCP Guard panel.",
                )
            return _unauthorized(rt.resource_metadata_url, "invalid_token" if token else None)

        ip = client_ip(request)
        rt.store.touch(conn, ip)
        if not rt.limit_mcp_conn.hit(conn.id):
            return _json(protocol.error(None, -32000, TEXT["rate_limited"]), status=429)

        if request.content_length is not None and request.content_length > MAX_BODY:
            return _json(protocol.error(None, protocol.INVALID_REQUEST, "request too large"), status=413)
        raw = await request.content.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            return _json(protocol.error(None, protocol.INVALID_REQUEST, "request too large"), status=413)
        try:
            msg = json.loads(raw)
        except (ValueError, RecursionError):
            return _json(protocol.error(None, protocol.PARSE_ERROR, "parse error"), status=400)
        if isinstance(msg, list):
            # JSON-RPC batches were removed from MCP in 2025-06-18.
            return _json(protocol.error(None, protocol.INVALID_REQUEST, "batches are not supported"))

        response = await protocol.handle(rt, conn, msg, ip)
        if response is None:
            return _empty(status=202)
        headers: dict[str, str] = {}
        if session := request.headers.get("Mcp-Session-Id"):
            headers["Mcp-Session-Id"] = session[:128]  # echoed, never relied on (§8.1)
        return _json(response, headers=headers)
