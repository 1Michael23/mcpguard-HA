"""OAuth 2.1 authorization server with phone consent (plan §7).

Every view is `requires_auth = False` and *returns* its 4xx responses: a raised
`HTTPUnauthorized` would feed HA's IP bans (M0 C6, §17.1).
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import html
import json
import logging
import re
import secrets
import time
from typing import Any
from urllib.parse import SplitResult, urlencode, urlsplit

from aiohttp import ClientError, ClientTimeout, web

from homeassistant.components.http import KEY_HASS, HomeAssistantView
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..approvals.broker import APPROVED, Prompt
from ..approvals.words import code_words
from ..const import (
    ASM_WELL_KNOWN,
    AUTHORIZE,
    AUTHORIZE_JS,
    AUTHORIZE_STATUS,
    CIMD_CACHE_TTL,
    CIMD_MAX_BYTES,
    CLAUDE_CALLBACK,
    COOKIE_NAME,
    COOKIE_PATH,
    DOMAIN,
    MAX_OPEN_REQUESTS,
    MODE_QUIET,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
    REQUEST_TTL,
    REVOKE,
    SCOPE,
    TOKEN,
)
from ..readfilter import sanitize_text
from ..runtime import CimdEntry, Runtime
from ..store import token_hash

_LOGGER = logging.getLogger(__name__)

NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
PAGE_HEADERS = {
    **NO_STORE,
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_PKCE_CHALLENGE = re.compile(r"^[A-Za-z0-9_-]{43,128}$")
_PKCE_VERIFIER = re.compile(r"^[A-Za-z0-9._~-]{43,128}$")


def runtime_of(request: web.Request) -> Runtime | None:
    return request.app[KEY_HASS].data.get(DOMAIN)


def client_ip(request: web.Request) -> str | None:
    return request.remote


def not_found() -> web.Response:
    return web.Response(status=404, headers=NO_STORE)


def oauth_error(error: str, desc: str, status: int = 400) -> web.Response:
    return web.json_response({"error": error, "error_description": desc}, status=status, headers=NO_STORE)


def page(title: str, body: str, status: int = 200) -> web.Response:
    doc = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{html.escape(title)}</title></head>"
        "<body style='font-family:system-ui,sans-serif;max-width:32rem;margin:3rem auto;padding:0 1rem;"
        "line-height:1.5'>"
        f"{body}</body></html>"
    )
    return web.Response(text=doc, status=status, content_type="text/html", headers=PAGE_HEADERS)


# ---- metadata (§7.3) -----------------------------------------------------------------


def prm_document(rt: Runtime) -> dict[str, Any]:
    return {
        "resource": rt.resource,
        "authorization_servers": [rt.issuer],
        "bearer_methods_supported": ["header"],
        "scopes_supported": [SCOPE],
        "resource_name": "MCP Guard for Home Assistant",
    }


def asm_document(rt: Runtime) -> dict[str, Any]:
    return {
        "issuer": rt.issuer,
        "authorization_endpoint": rt.base_url + AUTHORIZE,
        "token_endpoint": rt.base_url + TOKEN,
        "revocation_endpoint": rt.base_url + REVOKE,
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "client_id_metadata_document_supported": True,
        "scopes_supported": [SCOPE],
        "authorization_response_iss_parameter_supported": True,
    }


class _OAuthView(HomeAssistantView):
    """Every OAuth response, including wrong-method rejections, is no-store."""

    requires_auth = False
    allowed_method = "GET"

    async def _method_not_allowed(self, request: web.Request) -> web.Response:
        return web.Response(status=405, headers={**NO_STORE, "Allow": self.allowed_method})

    async def post(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)

    async def put(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)

    async def patch(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)

    async def delete(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)

    async def head(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)


class _GetOAuthView(_OAuthView):
    async def get(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)


class _PostOAuthView(_OAuthView):
    allowed_method = "POST"

    async def get(self, request: web.Request) -> web.Response:
        return await self._method_not_allowed(request)


class _JsonDocView(_GetOAuthView):
    cors_allowed = True

    def document(self, rt: Runtime) -> dict[str, Any]:
        raise NotImplementedError

    async def get(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return not_found()
        return web.json_response(self.document(rt), headers=NO_STORE)


class PrmWellKnownView(_JsonDocView):
    url = PRM_WELL_KNOWN
    name = "api:mcpguard:prm"

    def document(self, rt: Runtime) -> dict[str, Any]:
        return prm_document(rt)


class PrmFallbackView(_JsonDocView):
    """Same document outside .well-known; advertised when our route is shadowed (§7.2)."""

    url = PRM_FALLBACK
    name = "api:mcpguard:prm_fallback"

    def document(self, rt: Runtime) -> dict[str, Any]:
        return prm_document(rt)


class AsmView(_JsonDocView):
    url = ASM_WELL_KNOWN
    name = "api:mcpguard:asm"

    def document(self, rt: Runtime) -> dict[str, Any]:
        return asm_document(rt)


# ---- redirect URIs (§7.5) ----------------------------------------------------------


def _parse_loopback(uri: str) -> SplitResult | None:
    if not isinstance(uri, str) or not uri or "#" in uri or any(ch.isspace() or ord(ch) < 0x20 for ch in uri):
        return None
    try:
        p = urlsplit(uri)
        if p.scheme != "http" or p.hostname not in LOOPBACK_HOSTS:
            return None
        if p.username is not None or p.password is not None:
            return None
        _ = p.port  # rejects malformed or out-of-range ports
    except ValueError:
        return None
    return p


def _is_loopback(uri: str) -> bool:
    return _parse_loopback(uri) is not None


def redirect_allowed(uri: str, listed: list[str]) -> bool:
    """Listed in the client's metadata (loopback: any port) and of an allowed shape."""
    if not isinstance(uri, str) or not uri or "#" in uri:
        return False
    if uri == CLAUDE_CALLBACK:
        return uri in listed
    p = _parse_loopback(uri)
    if p is None:
        return False
    for allowed in listed:
        if not isinstance(allowed, str):
            continue
        a = _parse_loopback(allowed)
        if a is None:
            continue
        if a.hostname == p.hostname and a.path == p.path and a.query == p.query:
            return True  # RFC 8252 §7.3: the port is not compared
    return False


def _valid_cimd_url(client_id: str) -> bool:
    if not isinstance(client_id, str) or not client_id or any(ch.isspace() or ord(ch) < 0x20 for ch in client_id):
        return False
    try:
        p = urlsplit(client_id)
    except ValueError:
        return False
    return p.scheme == "https" and bool(p.hostname) and p.username is None and p.password is None and not p.fragment


# ---- CIMD (§7.4) ----------------------------------------------------------------------


async def fetch_cimd(rt: Runtime, client_id: str) -> dict[str, Any] | None:
    if not _valid_cimd_url(client_id):
        return None
    cached = rt.cimd_cache.get(client_id)
    if cached and time.time() - cached.fetched_at < CIMD_CACHE_TTL:
        return cached.doc
    session = async_get_clientsession(rt.hass)
    try:
        async with session.get(
            client_id,
            timeout=ClientTimeout(total=5),
            allow_redirects=False,
            headers={"Accept": "application/json"},
        ) as resp:
            if resp.status != 200:
                _LOGGER.warning("Client metadata %s: HTTP %s", client_id, resp.status)
                return None
            raw = await resp.content.read(CIMD_MAX_BYTES + 1)
    except (ClientError, TimeoutError, ValueError) as err:
        _LOGGER.warning("Client metadata %s: %s", client_id, err)
        return None
    if len(raw) > CIMD_MAX_BYTES:
        return None
    try:
        doc = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(doc, dict) or doc.get("client_id") != client_id:
        _LOGGER.warning("Client metadata %s: client_id mismatch", client_id)
        return None
    rt.cimd_cache[client_id] = CimdEntry(doc, time.time())  # failures are never cached
    return doc


# ---- connection requests (§7.6) ------------------------------------------------------


@dataclass
class ConnRequest:
    id: str
    words: str
    binding_hash: str
    client_id: str
    client_name: str
    profile: str
    redirect_uri: str
    code_challenge: str
    state: str
    resource: str | None
    created: float
    prompt_id: str | None = None
    status: str = "pending"  # pending | approved | rejected | expired
    redirect: str | None = None

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "client": self.client_name,
            "client_id": self.client_id,
            "profile": self.profile,
            "words": self.words,
            "status": self.status,
            "prompt_id": self.prompt_id,
        }


def prune_requests(rt: Runtime) -> None:
    now = time.monotonic()
    for rid, req in list(rt.requests.items()):
        if req.status == "pending" and now - req.created > REQUEST_TTL:
            req.status = "expired"
        if now - req.created > REQUEST_TTL + 300:
            del rt.requests[rid]


class AuthorizeView(_GetOAuthView):
    url = AUTHORIZE
    name = "api:mcpguard:authorize"

    async def get(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return not_found()
        q = request.query

        def fail(error: str, desc: str, status: int = 400) -> web.Response:
            rt.audit.event(
                "connection_request_rejected",
                source_ip=client_ip(request),
                detail={"reason": desc, "error": error, "client_id": q.get("client_id", "")[:200]},
            )
            return oauth_error(error, desc, status)

        # Nothing below redirects to the client until the redirect URI is validated,
        # so every error is returned here as a machine-readable OAuth error
        # (RFC 6749 §4.1.2.1).
        if not rt.limit_authorize_ip.hit(client_ip(request) or "?"):
            rt.notice("dropped_requests", "MCP Guard", "Connection requests were dropped by the rate limit.")
            # Do not write an audit record per dropped request: that would let an
            # unauthenticated client flush the audit ring buffer.
            return oauth_error("slow_down", "Too many connection requests. Try again later.", 429)
        client_id = q.get("client_id", "")
        clients = rt.clients()
        if client_id not in clients:
            return fail("invalid_client", "This client is not allowed to connect.")
        if not _valid_cimd_url(client_id):
            return fail("invalid_client", "Client ID must be an HTTPS URL.")
        if rt.policy is None:
            return fail(
                "temporarily_unavailable", "MCP Guard's policy is invalid; fix it in Home Assistant first.", 503
            )
        if rt.mode == MODE_QUIET:
            # §10.8: Quiet sends nothing to phones, consent prompts included (B34).
            return fail(
                "temporarily_unavailable", "MCP Guard is in quiet mode; connect again when the owner is available.", 503
            )

        doc = await fetch_cimd(rt, client_id)
        if doc is None:
            return fail("invalid_client", "Could not fetch the client's metadata.")
        redirect_uri = q.get("redirect_uri", "")
        if not redirect_allowed(redirect_uri, list(doc.get("redirect_uris") or [])):
            return fail("invalid_request", "Redirect URI is not allowed for this client.")
        if q.get("response_type") != "code":
            return fail("unsupported_response_type", "response_type must be code.")
        challenge = q.get("code_challenge", "")
        if q.get("code_challenge_method") != "S256" or not _PKCE_CHALLENGE.fullmatch(challenge):
            return fail("invalid_request", "PKCE with S256 is required.")
        if not q.get("state"):
            return fail("invalid_request", "state is required.")
        resource = q.get("resource")
        if resource is not None and resource != rt.resource:
            return fail("invalid_target", "resource does not match this server.")
        scope = q.get("scope")
        if scope is not None and set(scope.split()) - {SCOPE}:
            return fail("invalid_scope", "Unsupported scope.")

        prune_requests(rt)
        if sum(1 for r in rt.requests.values() if r.status == "pending") >= MAX_OPEN_REQUESTS:
            rt.notice("dropped_requests", "MCP Guard", "Connection requests were dropped: too many open.")
            return oauth_error("slow_down", "Too many open connection requests. Try again in a few minutes.", 429)
        if not rt.broker.approvers():
            return fail("temporarily_unavailable", "No approver phones are configured.", 503)

        info = clients[client_id]
        name = sanitize_text(doc.get("client_name") or info["name"]) or info["name"]
        binding = secrets.token_urlsafe(16)
        req = ConnRequest(
            id="r_" + secrets.token_urlsafe(9),
            words=code_words(),
            binding_hash=token_hash(binding),
            client_id=client_id,
            client_name=name,
            profile=info["profile"],
            redirect_uri=redirect_uri,
            code_challenge=challenge,
            state=q["state"],
            resource=resource,
            created=time.monotonic(),
        )
        rt.requests[req.id] = req

        def on_decided(prompt: Prompt) -> None:
            if prompt.state != APPROVED:
                if req.status == "pending":
                    req.status = "rejected" if prompt.state == "rejected" else "expired"
                return
            if req.status != "pending":
                return
            code = rt.store.issue_code(
                client_id=req.client_id,
                client_name=req.client_name,
                profile=req.profile,
                redirect_uri=req.redirect_uri,
                code_challenge=req.code_challenge,
                resource=req.resource,
                approved_by=prompt.decided_by,
            )
            params = {"code": code, "state": req.state, "iss": rt.issuer}
            sep = "&" if "?" in req.redirect_uri else "?"
            req.redirect = f"{req.redirect_uri}{sep}{urlencode(params)}"
            req.status = "approved"

        try:
            prompt = await rt.broker.create(
                "connect",
                f"{name} wants to connect",
                f"{name} wants to connect to MCP Guard. Code: {req.words}",
                ttl=REQUEST_TTL,
                details_uri="/mcpguard/connections",
                on_decided=on_decided,
            )
        except Exception:
            rt.requests.pop(req.id, None)
            _LOGGER.exception("Could not create connection request prompt")
            return fail("temporarily_unavailable", "Could not send the approval prompt.", 503)
        req.prompt_id = prompt.id
        rt.audit.event(
            "connection_requested",
            client=name,
            source_ip=client_ip(request),
            detail={"request_id": req.id, "client_id": client_id, "profile": req.profile},
        )

        body = (
            f"<h1>Approve on your phone</h1><p><b>{html.escape(name)}</b> wants to connect to "
            "Home Assistant through MCP Guard.</p>"
            f"<p style='font-size:2rem;font-weight:600;margin:1.5rem 0'>{html.escape(req.words)}</p>"
            "<p>Check that your phone shows the same code, then tap <b>Approve</b>. "
            "If the codes differ, tap <b>Reject</b>.</p>"
            f"<p id='status' data-id='{html.escape(req.id)}' aria-live='polite'>Waiting for approval…</p>"
            "<p><small>No notification? Approve it in Home Assistant: MCP Guard → Connections.</small></p>"
            f"<script src='{AUTHORIZE_JS}'></script>"
        )
        resp = page("Approve on your phone", body)
        resp.set_cookie(
            COOKIE_NAME, binding, httponly=True, secure=True, samesite="Lax", path=COOKIE_PATH, max_age=REQUEST_TTL
        )
        return resp


AUTHORIZE_SCRIPT = """
(function () {
  var el = document.getElementById('status');
  var id = el.getAttribute('data-id');
  function poll() {
    fetch('__STATUS__?id=' + encodeURIComponent(id), {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { return r.json(); })
      .then(function (s) {
        if (s.state === 'approved' && s.redirect) {
          el.textContent = 'Approved. Returning to the app…';
          location.assign(s.redirect);
          return;
        }
        if (s.state === 'pending') { setTimeout(poll, 2000); return; }
        if (s.state === 'rejected') { el.textContent = 'Rejected. You can close this page.'; return; }
        if (s.state === 'expired') { el.textContent = 'Expired. Start again from the app.'; return; }
        el.textContent = 'This request is no longer valid. Start again from the app.';
      })
      .catch(function () { el.textContent = 'Lost contact, retrying…'; setTimeout(poll, 4000); });
  }
  poll();
})();
""".replace("__STATUS__", AUTHORIZE_STATUS)


class AuthorizeScriptView(_GetOAuthView):
    url = AUTHORIZE_JS
    name = "api:mcpguard:authorize_js"

    async def get(self, request: web.Request) -> web.Response:
        if runtime_of(request) is None:
            return not_found()
        return web.Response(text=AUTHORIZE_SCRIPT, content_type="application/javascript", headers=PAGE_HEADERS)


class AuthorizeStatusView(_GetOAuthView):
    url = AUTHORIZE_STATUS
    name = "api:mcpguard:authorize_status"

    async def get(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return not_found()
        prune_requests(rt)
        req = rt.requests.get(request.query.get("id", ""))
        cookie = request.cookies.get(COOKIE_NAME)
        if req is None or not cookie or not secrets.compare_digest(token_hash(cookie), req.binding_hash):
            return web.json_response({"state": "unknown"}, status=404, headers=NO_STORE)
        body: dict[str, Any] = {"state": req.status}
        if req.status == "approved" and req.redirect:
            body["redirect"] = req.redirect
            req.redirect = None  # hand the code to the bound browser once
            req.status = "used"
        return web.json_response(body, headers=NO_STORE)


# ---- token and revocation ------------------------------------------------------------


def pkce_ok(verifier: str, challenge: str) -> bool:
    if not isinstance(verifier, str) or not isinstance(challenge, str):
        return False
    if not _PKCE_VERIFIER.fullmatch(verifier) or not _PKCE_CHALLENGE.fullmatch(challenge):
        return False
    digest = hashlib.sha256(verifier.encode()).digest()
    computed = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    return secrets.compare_digest(computed, challenge)


class TokenView(_PostOAuthView):
    url = TOKEN
    name = "api:mcpguard:token"
    cors_allowed = True

    async def post(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return not_found()
        try:
            form = await request.post()
        except Exception:
            _LOGGER.debug("Could not parse token request body", exc_info=True)
            return oauth_error("invalid_request", "malformed request body")
        grant = str(form.get("grant_type", ""))
        client_id = str(form.get("client_id", ""))
        if client_id not in rt.clients():
            return oauth_error("invalid_client", "unknown client", 401)
        if not rt.limit_token_client.hit(client_id):
            return oauth_error("slow_down", "too many token requests", 429)
        resource = form.get("resource")

        if grant == "authorization_code":
            code = rt.store.consume_code(str(form.get("code", "")))
            if code is None:
                return oauth_error("invalid_grant", "code invalid, used or expired")
            if code["client_id"] != client_id:
                return oauth_error("invalid_grant", "client_id mismatch")
            if str(form.get("redirect_uri", "")) != code["redirect_uri"]:
                return oauth_error("invalid_grant", "redirect_uri mismatch")
            if not pkce_ok(str(form.get("code_verifier", "")), code["code_challenge"]):
                return oauth_error("invalid_grant", "PKCE verification failed")
            if resource is not None and str(resource) != rt.resource:
                return oauth_error("invalid_target", "resource does not match this server")
            conn = await rt.store.create_connection(
                client_id=client_id,
                client_name=code["client_name"],
                profile=code["profile"],
                kind="oauth",
                approved_by=code["approved_by"],
            )
            issued = await rt.store.issue_pair(conn)
            rt.audit.event(
                "connection_created",
                connection_id=conn.id,
                client=conn.client_name,
                profile=conn.profile,
                approver=conn.approved_by,
                source_ip=client_ip(request),
            )
        elif grant == "refresh_token":
            if resource is not None and str(resource) != rt.resource:
                return oauth_error("invalid_target", "resource does not match this server")
            refresh_token = str(form.get("refresh_token", ""))
            family = rt.store.refresh_family(refresh_token)
            if family is not None and not rt.limit_token_family.hit(family):
                return oauth_error("slow_down", "too many token requests", 429)
            result = await rt.store.refresh(refresh_token, client_id)
            if isinstance(result, str):
                if result == "reuse":
                    reused = rt.store.connections.get(family) if family else None
                    rt.audit.event(
                        "refresh_token_reuse",
                        connection_id=reused.id if reused else None,
                        client=reused.client_name if reused else None,
                        detail={"client_id": client_id},
                    )
                    if reused is not None:
                        rt.audit.event(
                            "connection_revoked",
                            connection_id=reused.id,
                            client=reused.client_name,
                            detail={"via": "refresh_reuse", "client_id": client_id},
                        )
                    rt.notice(
                        "refresh_reuse",
                        "MCP Guard: connection revoked",
                        f"A refresh token for {rt.clients()[client_id]['name']} was used twice, so its "
                        "connection was revoked. Reconnect from the app if this was you.",
                    )
                return oauth_error("invalid_grant", "refresh token invalid")
            conn, issued = result
        else:
            return oauth_error("unsupported_grant_type", "use authorization_code or refresh_token")

        return web.json_response(
            {
                "access_token": issued.access_token,
                "token_type": "Bearer",
                "expires_in": issued.expires_in,
                "refresh_token": issued.refresh_token,
                "scope": SCOPE,
            },
            headers=NO_STORE,
        )


class RevokeView(_PostOAuthView):
    url = REVOKE
    name = "api:mcpguard:revoke"
    cors_allowed = True

    async def post(self, request: web.Request) -> web.Response:
        rt = runtime_of(request)
        if rt is None:
            return not_found()
        try:
            form = await request.post()
        except Exception:
            _LOGGER.debug("Could not parse revocation request body", exc_info=True)
            return web.Response(status=200, headers=NO_STORE)
        value = str(form.get("token", ""))
        if value:
            conn = rt.store.token_connection(value)
            was_live = conn is not None and not conn.revoked
            if await rt.store.revoke_token(value) and was_live and conn is not None:
                rt.audit.event(
                    "connection_revoked",
                    connection_id=conn.id,
                    client=conn.client_name,
                    detail={"via": "oauth_revoke"},
                )
        return web.Response(status=200, headers=NO_STORE)  # RFC 7009: always 200


VIEWS = (
    PrmWellKnownView,
    PrmFallbackView,
    AsmView,
    AuthorizeView,
    AuthorizeScriptView,
    AuthorizeStatusView,
    TokenView,
    RevokeView,
)
