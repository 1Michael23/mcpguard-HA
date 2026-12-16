"""Metadata, MCP endpoint, probe and report views (checks C1, C2, C6, C9, C15)."""

from __future__ import annotations

import json
import re
from typing import Any

from aiohttp import web

from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView

from .const import (
    ASM_APPENDED,
    ASM_WELL_KNOWN,
    DOMAIN,
    MCP_PATH,
    OIDC_APPENDED,
    OIDC_INSERTED,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
    PROBE,
    REGISTER,
    REPORT,
    SUPPORTED_PROTOCOLS,
)
from .data import SpikeData
from .obs import request_facts
from .oauth import NO_STORE

MAX_BODY = 64 * 1024
UNTRUSTED = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")

INSTRUCTIONS = (
    "You are connected to the MCP Guard M0 spike, a throwaway test server. "
    "Call spike_echo to check connectivity. spike_ask sends an approval prompt to the "
    "owner's phone and returns pending; tell the user to check their phone, then call "
    "spike_wait with the proposal_id until it is no longer pending."
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "spike_echo",
        "description": "Return what the server saw about this request (connectivity check).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "spike_ask",
        "description": "Ask the owner to approve a dummy action on their phone. Returns pending.",
        "inputSchema": {
            "type": "object",
            "properties": {"reason": {"type": "string", "maxLength": 120}},
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False},
    },
    {
        "name": "spike_wait",
        "description": "Wait up to wait_seconds for a pending approval to change state.",
        "inputSchema": {
            "type": "object",
            "required": ["proposal_id"],
            "properties": {
                "proposal_id": {"type": "string"},
                "wait_seconds": {"type": "integer", "minimum": 0, "maximum": 20, "default": 20},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]


def _spike(request: web.Request) -> SpikeData:
    return request.app[KEY_HASS].data[DOMAIN]


def _json(body: Any, status: int = 200, headers: dict[str, str] | None = None) -> web.Response:
    return web.Response(
        text=json.dumps(body, default=str),
        status=status,
        content_type="application/json",
        headers={**NO_STORE, **(headers or {})},
    )


# ---- metadata ------------------------------------------------------------------


class ProtectedResourceView(HomeAssistantView):
    """RFC 9728 metadata, at the .well-known path (C2) and the fallback path (C2b)."""

    url = PRM_WELL_KNOWN
    extra_urls = [PRM_FALLBACK]
    name = "api:mcpguard_spike:prm"
    requires_auth = False
    cors_allowed = True

    async def get(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        spike.obs.add("metadata.prm", served_by="mcpguard_spike", request=request_facts(request))
        return _json(
            {
                "resource": spike.resource(),
                "authorization_servers": [spike.issuer()],
                "bearer_methods_supported": ["header"],
                "scopes_supported": ["mcp"],
                "resource_name": "MCP Guard spike",
            }
        )


class AuthServerMetadataView(HomeAssistantView):
    url = ASM_WELL_KNOWN
    name = "api:mcpguard_spike:asm"
    requires_auth = False
    cors_allowed = True

    async def get(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        spike.obs.add("metadata.asm", request=request_facts(request))
        issuer = spike.issuer()
        doc: dict[str, Any] = {
            "issuer": issuer,
            "authorization_endpoint": f"{issuer}/oauth/authorize",
            "token_endpoint": f"{issuer}/oauth/token",
            "revocation_endpoint": f"{issuer}/oauth/revoke",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"],
            "client_id_metadata_document_supported": True,
            "scopes_supported": ["mcp"],
        }
        if spike.dcr_enabled:
            doc["registration_endpoint"] = spike.base_url() + REGISTER
        return _json(doc)


class OtherDiscoveryView(HomeAssistantView):
    """Discovery locations the plan does not serve; recorded to learn client probing order."""

    url = OIDC_INSERTED
    extra_urls = [OIDC_APPENDED, ASM_APPENDED]
    name = "api:mcpguard_spike:other_discovery"
    requires_auth = False
    cors_allowed = True

    async def get(self, request: web.Request) -> web.Response:
        _spike(request).obs.add("metadata.other_probe", request=request_facts(request))
        return _json({"error": "not_found"}, status=404)


# ---- MCP -----------------------------------------------------------------------


class McpView(HomeAssistantView):
    url = MCP_PATH
    name = "api:mcpguard_spike:mcp"
    requires_auth = False  # own bearer check; HA session tokens are not accepted

    async def get(self, request: web.Request) -> web.Response:
        _spike(request).obs.add("mcp.get", request=request_facts(request))
        return _json({"error": "SSE stream not supported"}, status=405, headers={"Allow": "POST"})

    async def delete(self, request: web.Request) -> web.Response:
        _spike(request).obs.add("mcp.delete", request=request_facts(request))
        return _json({"error": "no sessions"}, status=405, headers={"Allow": "POST"})

    async def post(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        facts = request_facts(request)
        auth = request.headers.get("Authorization", "")
        scheme, _, cred = auth.partition(" ")
        tok = spike.valid_access(cred) if scheme.lower() == "bearer" else None
        if tok is None:
            # Return (never raise HTTPUnauthorized): HA's ban middleware only counts the
            # raised exception, so this must not feed ip_ban / "Login attempt failed" (C6).
            header = f'Bearer resource_metadata="{spike.resource_metadata_url()}"'
            if cred:
                header += ', error="invalid_token"'
            spike.obs.add("mcp.unauthorized", had_token=bool(cred), token_prefix=cred[:8] or None, request=facts)
            return _json({"error": "unauthorized"}, status=401, headers={"WWW-Authenticate": header})

        raw = await request.content.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            return _json({"error": "body too large"}, status=413)
        try:
            msg = json.loads(raw)
        except ValueError:
            return _json(_rpc_error(None, -32700, "parse error"))
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
            return _json(_rpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid request"))

        method = msg["method"]
        spike.obs.add(
            "mcp.request",
            method=method,
            rpc_id=msg.get("id"),
            client_id=tok.client_id,
            protocol_header=request.headers.get("MCP-Protocol-Version"),
            session_header=request.headers.get("Mcp-Session-Id"),
            params=_summarise_params(method, msg.get("params")),
            request=facts,
        )
        if "id" not in msg:  # notification
            return web.Response(status=202, headers=NO_STORE)
        result = await self._dispatch(spike, request, tok.client_id, method, msg.get("params") or {})
        if isinstance(result, tuple):
            body = _rpc_error(msg["id"], *result)
        else:
            body = {"jsonrpc": "2.0", "id": msg["id"], "result": result}
        headers = {}
        if sid := request.headers.get("Mcp-Session-Id"):
            headers["Mcp-Session-Id"] = sid
        return _json(body, headers=headers)

    async def _dispatch(
        self, spike: SpikeData, request: web.Request, client_id: str, method: str, params: dict[str, Any]
    ) -> dict[str, Any] | tuple[int, str]:
        if method == "initialize":
            asked = params.get("protocolVersion")
            version = asked if asked in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
            spike.obs.add(
                "mcp.initialize",
                asked=asked,
                answered=version,
                client_info=params.get("clientInfo"),
                capabilities=params.get("capabilities"),
            )
            return {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "mcpguard-ha-spike", "version": "0.0.1"},
                "instructions": INSTRUCTIONS,
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": TOOLS}
        if method == "tools/call":
            return await self._call_tool(spike, request, client_id, params)
        return (-32601, "Method not found")

    async def _call_tool(
        self, spike: SpikeData, request: web.Request, client_id: str, params: dict[str, Any]
    ) -> dict[str, Any] | tuple[int, str]:
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "spike_echo":
            facts = request_facts(request)
            out = {
                "client_id": client_id,
                "remote": facts["remote"],
                "is_cloud_request": facts["is_cloud_request"],
                "protocol_header": request.headers.get("MCP-Protocol-Version"),
                "session_header": request.headers.get("Mcp-Session-Id"),
                "user_agent": request.headers.get("User-Agent"),
            }
            return _tool_result(out, "Connected to MCP Guard spike.")
        if name == "spike_ask":
            reason = UNTRUSTED.sub("", str(args.get("reason", "")))[:120]
            msg = "Approve a dummy spike action."
            if reason:
                msg += f" Reason given, unverified: {reason}"
            prompt = await spike.broker.create("tool", "Claude wants to act (spike)", msg)
            out = {"status": "pending", "proposal_id": prompt.id, **prompt.public()}
            return _tool_result(
                out,
                "Waiting for approval on the owner's phone. Ask the user to check their phone, then call spike_wait.",
            )
        if name == "spike_wait":
            try:
                wait = max(0, min(20, int(args.get("wait_seconds", 20))))
            except (TypeError, ValueError):
                return _tool_result({"error": "wait_seconds must be an integer"}, "Invalid arguments.", is_error=True)
            prompt = await spike.broker.wait(str(args.get("proposal_id", "")), wait)
            if prompt is None:
                return _tool_result({"error": "unknown proposal"}, "Unknown proposal.", is_error=True)
            spike.obs.add("mcp.wait_returned", prompt=prompt.id, state=prompt.state, waited_max=wait)
            return _tool_result(prompt.public(), f"Proposal is {prompt.state}.")
        return (-32602, "unknown tool")


def _tool_result(structured: dict[str, Any], text: str, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": f"{text}\n{json.dumps(structured, default=str)}"}],
        "structuredContent": structured,
        "isError": is_error,
    }


def _rpc_error(rpc_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": code, "message": message}}


def _summarise_params(method: str, params: Any) -> Any:
    if method == "initialize" and isinstance(params, dict):
        return {k: params.get(k) for k in ("protocolVersion", "clientInfo", "capabilities")}
    if method == "tools/call" and isinstance(params, dict):
        return {"name": params.get("name"), "argument_keys": sorted((params.get("arguments") or {}).keys())}
    return None


# ---- probe & report -------------------------------------------------------------


class ProbeView(HomeAssistantView):
    """Unauthenticated: records what the server sees about a request (C1, C9)."""

    url = PROBE
    name = "api:mcpguard_spike:probe"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        facts = request_facts(request)
        _spike(request).obs.add("probe", label=request.query.get("label"), request=facts)
        # Echo only network facts, never headers, to anonymous callers.
        return _json({k: facts[k] for k in ("remote", "peername", "is_cloud_request", "scheme", "host")})


class ReportView(HomeAssistantView):
    """Admin-only (HA auth): everything observed, plus a per-check digest."""

    url = REPORT
    name = "api:mcpguard_spike:report"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        if not request[KEY_HASS_USER].is_admin:
            return _json({"error": "admin only"}, status=403)
        spike = _spike(request)
        obs = spike.obs
        digest = {
            "C1_cloud_requests_seen": sum(
                1 for i in obs.items() if (i.get("request") or {}).get("is_cloud_request")
            ),
            "C2_prm_served_by_spike": [i["request"]["path"] for i in obs.items("metadata.prm")],
            "C4_discovery_order": [
                (i["kind"], (i.get("request") or {}).get("path")) for i in obs.items("metadata")
            ],
            "C4_dcr_attempts": len(obs.items("oauth.dcr_attempt")),
            "C4_cimd_docs": [i.get("document") for i in obs.items("oauth.cimd_fetched")],
            "C4_tokens_issued": [
                {"client_id": i["client_id"], "via": i["via"]} for i in obs.items("oauth.token_issued")
            ],
            "C4_initialize": [
                {"asked": i["asked"], "client_info": i["client_info"]} for i in obs.items("mcp.initialize")
            ],
            "C6_unauthorized_count": len(obs.items("mcp.unauthorized")),
            "C7_action_events": [
                {"checks": i["checks"], "context": i["context"], "owners": i["context_user_owns_devices"],
                 "origin": i["origin"], "data_keys": i["data_keys"]}
                for i in obs.items("event.action")
            ],
            "C7_received_events": len(obs.items("event.received")),
            "C9_remote_addresses": sorted(
                {
                    f"{(i.get('request') or {}).get('remote')} cloud={(i.get('request') or {}).get('is_cloud_request')}"
                    for i in obs.items()
                    if i.get("request")
                }
            ),
        }
        return _json(
            {
                "facts": obs.facts,
                "digest": digest,
                "counts": obs.kinds(),
                "prompts": [p.public() for p in spike.broker.prompts.values()],
                "observations": obs.items(),
            }
        )


VIEWS = (
    ProtectedResourceView,
    AuthServerMetadataView,
    OtherDiscoveryView,
    McpView,
    ProbeView,
    ReportView,
)
