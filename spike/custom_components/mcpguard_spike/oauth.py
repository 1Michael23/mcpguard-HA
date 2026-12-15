"""Stub OAuth 2.1 authorization server with phone consent (checks C3, C4, C5, C14).

Faithful enough to the plan (§7) for claude.ai / Claude Code to complete a real
flow, and verbose: every parameter the clients send is recorded so the real
implementation can be written against observed behaviour, not assumptions.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode, urlsplit

from aiohttp import ClientError, ClientTimeout, web

from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    AUTHORIZE,
    AUTHORIZE_JS,
    AUTHORIZE_STATUS,
    CLAUDE_CHAT_CIMD,
    CLAUDE_CODE_CIMD,
    DOMAIN,
    REGISTER,
    REVOKE,
    TOKEN,
)
from .data import Client, ConnRequest, SpikeData, token_hash
from .obs import request_facts, short_hash
from .prompts import Prompt
from .words import code_words

NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
PAGE_HEADERS = {
    **NO_STORE,
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
COOKIE = "mcpg_bind"
CIMD_MAX_BYTES = 64 * 1024
DEFAULT_NAMES = {CLAUDE_CHAT_CIMD: "Claude chat", CLAUDE_CODE_CIMD: "Claude Code"}
LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1")


def _spike(request: web.Request) -> SpikeData:
    from homeassistant.components.http import KEY_HASS  # noqa: PLC0415

    return request.app[KEY_HASS].data[DOMAIN]


def _oauth_error(error: str, desc: str, status: int = 400) -> web.Response:
    return web.json_response({"error": error, "error_description": desc}, status=status, headers=NO_STORE)


def _page(title: str, body: str, status: int = 200, extra_headers: dict[str, str] | None = None) -> web.Response:
    doc = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{html.escape(title)}</title></head>"
        "<body style='font-family:system-ui;max-width:32rem;margin:3rem auto;padding:0 1rem'>"
        f"{body}</body></html>"
    )
    return web.Response(
        text=doc, status=status, content_type="text/html", headers={**PAGE_HEADERS, **(extra_headers or {})}
    )


def _redirect_shape_ok(uri: str) -> bool:
    """Plan §7.5: claude.ai callback or loopback with a port."""
    if uri == "https://claude.ai/api/mcp/auth_callback":
        return True
    parts = urlsplit(uri)
    return parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS and parts.port is not None


async def _fetch_cimd(spike: SpikeData, client_id: str) -> tuple[dict[str, Any] | None, str | None]:
    session = async_get_clientsession(spike.hass)
    try:
        async with session.get(
            client_id, timeout=ClientTimeout(total=5), allow_redirects=False, headers={"Accept": "application/json"}
        ) as resp:
            raw = await resp.content.read(CIMD_MAX_BYTES + 1)
            meta = {"status": resp.status, "content_type": resp.content_type, "bytes": len(raw)}
            if resp.status != 200:
                return None, f"http {resp.status}"
            if len(raw) > CIMD_MAX_BYTES:
                return None, "too large"
            doc = json.loads(raw)
            spike.obs.add("oauth.cimd_fetched", client_id=client_id, response=meta, document=doc)
            return doc, None
    except (ClientError, TimeoutError, ValueError) as err:
        spike.obs.add("oauth.cimd_failed", client_id=client_id, error=repr(err))
        return None, repr(err)


class AuthorizeView(HomeAssistantView):
    url = AUTHORIZE
    name = "api:mcpguard_spike:authorize"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        q = request.query
        spike.obs.add("oauth.authorize", request=request_facts(request), params_seen=sorted(q))

        def fail(reason: str) -> web.Response:
            spike.obs.add("oauth.authorize_rejected", reason=reason, client_id=q.get("client_id"))
            return _page("Cannot connect", f"<h1>Cannot connect</h1><p>{html.escape(reason)}</p>", status=400)

        client_id = q.get("client_id", "")
        redirect_uri = q.get("redirect_uri", "")
        if q.get("response_type") != "code":
            return fail("response_type must be code")
        if not q.get("code_challenge") or q.get("code_challenge_method") != "S256":
            return fail("PKCE S256 required")
        if not spike.client_allowed(client_id):
            return fail(f"client_id not allowlisted: {client_id[:200]}")

        if client_id in spike.dcr_clients:
            client = spike.dcr_clients[client_id]
            if redirect_uri not in client.redirect_uris and not _loopback_match(redirect_uri, client.redirect_uris):
                return fail("redirect_uri not registered")
        else:
            doc, err = await _fetch_cimd(spike, client_id)
            if doc is None:
                return fail(f"client metadata fetch failed: {err}")
            checks = {
                "client_id_matches_url": doc.get("client_id") == client_id,
                "redirect_uri_listed": redirect_uri in (doc.get("redirect_uris") or []),
                "token_endpoint_auth_method": doc.get("token_endpoint_auth_method"),
            }
            spike.obs.add("oauth.cimd_checks", client_id=client_id, redirect_uri=redirect_uri, checks=checks)
            if not checks["client_id_matches_url"]:
                return fail("client metadata client_id mismatch")
            # Loopback redirects may use any port (RFC 8252 §7.3): compare without port.
            if not checks["redirect_uri_listed"] and not _loopback_match(redirect_uri, doc.get("redirect_uris") or []):
                return fail("redirect_uri not in client metadata")
            client = Client(
                client_id=client_id,
                client_name=str(doc.get("client_name") or DEFAULT_NAMES.get(client_id, "Unknown client"))[:64],
                redirect_uris=list(doc.get("redirect_uris") or []),
                source="cimd",
            )

        if not _redirect_shape_ok(redirect_uri):
            spike.obs.add("oauth.redirect_shape_unexpected", redirect_uri=redirect_uri)
            # Recorded, not enforced: the spike exists to learn the real shapes.

        open_reqs = [r for r in spike.requests.values() if r.status == "pending"]
        if len(open_reqs) >= 3:
            return fail("too many open connection requests")

        binding = secrets.token_urlsafe(16)
        req = ConnRequest(
            id="r_" + secrets.token_urlsafe(8),
            words=code_words(),
            binding_hash=token_hash(binding),
            client=client,
            redirect_uri=redirect_uri,
            code_challenge=q["code_challenge"],
            state=q.get("state"),
            scope=q.get("scope"),
            resource=q.get("resource"),
        )
        spike.requests[req.id] = req
        spike.obs.add(
            "oauth.request_created",
            request_id=req.id,
            client_id=client.client_id,
            client_name=client.client_name,
            client_source=client.source,
            redirect_uri=redirect_uri,
            has_state=req.state is not None,
            scope=req.scope,
            resource=req.resource,
            resource_matches=req.resource in (None, spike.resource()),
        )

        def on_decided(prompt: Prompt) -> None:
            if prompt.state == "approved":
                code = spike.issue(
                    "mcpg_ac_",
                    "code",
                    client.client_id,
                    family="f_" + secrets.token_urlsafe(8),
                    ttl=60,
                    redirect_uri=redirect_uri,
                    code_challenge=req.code_challenge,
                )
                params = {"code": code, "iss": spike.issuer()}
                if req.state is not None:
                    params["state"] = req.state
                sep = "&" if "?" in redirect_uri else "?"
                req.redirect = f"{redirect_uri}{sep}{urlencode(params)}"
                req.status = "approved"
            else:
                req.status = "rejected"

        prompt = await spike.broker.create(
            "connect",
            f"{client.client_name} wants to connect",
            f"{client.client_name} wants to connect to MCP Guard (spike). Code: {req.words}",
            on_decided=on_decided,
        )
        req.prompt_id = prompt.id

        body = (
            f"<h1>Approve on your phone</h1><p>{html.escape(client.client_name)} wants to connect.</p>"
            f"<p style='font-size:2rem;font-weight:600' id='words'>{html.escape(req.words)}</p>"
            "<p>Check that your phone shows the same code, then tap <b>Approve</b>.</p>"
            f"<p id='status' data-id='{html.escape(req.id)}'>Waiting…</p>"
            f"<p><small>Prompt {html.escape(prompt.id)} · fallback: call service "
            f"<code>{DOMAIN}.decide</code></small></p>"
            f"<script src='{AUTHORIZE_JS}'></script>"
        )
        resp = _page("Approve on your phone", body)
        resp.set_cookie(COOKIE, binding, httponly=True, secure=True, samesite="Lax", path="/api/mcpguard/oauth", max_age=900)
        return resp


def _loopback_match(uri: str, allowed: list[str]) -> bool:
    p = urlsplit(uri)
    if p.scheme != "http" or p.hostname not in LOOPBACK_HOSTS:
        return False
    for a in allowed:
        ap = urlsplit(a)
        if ap.scheme == p.scheme and ap.hostname == p.hostname and ap.path == p.path:
            return True
    return False


AUTHORIZE_SCRIPT = """
(function () {
  var el = document.getElementById('status');
  var id = el.getAttribute('data-id');
  function poll() {
    fetch('%s?id=' + encodeURIComponent(id), {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { return r.json(); })
      .then(function (s) {
        if (s.state === 'approved' && s.redirect) { el.textContent = 'Approved. Returning…'; location.assign(s.redirect); return; }
        if (s.state === 'pending') { el.textContent = 'Waiting… (' + s.prompt_state + ')'; setTimeout(poll, 2000); return; }
        el.textContent = 'Finished: ' + s.state;
      })
      .catch(function () { el.textContent = 'Lost contact, retrying…'; setTimeout(poll, 4000); });
  }
  poll();
})();
""" % AUTHORIZE_STATUS


class AuthorizeScriptView(HomeAssistantView):
    url = AUTHORIZE_JS
    name = "api:mcpguard_spike:authorize_js"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        return web.Response(text=AUTHORIZE_SCRIPT, content_type="application/javascript", headers=PAGE_HEADERS)


class AuthorizeStatusView(HomeAssistantView):
    url = AUTHORIZE_STATUS
    name = "api:mcpguard_spike:authorize_status"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        req = spike.requests.get(request.query.get("id", ""))
        cookie = request.cookies.get(COOKIE)
        bound = bool(req and cookie and secrets.compare_digest(token_hash(cookie), req.binding_hash))
        if req is not None and not req.status_logged:
            spike.obs.add("oauth.status_first_poll", request_id=req.id, cookie_present=cookie is not None, bound=bound)
            req.status_logged = True
        if req is None or not bound:
            return web.json_response({"state": "unknown"}, status=404, headers=NO_STORE)
        prompt = spike.broker.prompts.get(req.prompt_id or "")
        if prompt and prompt.state == "expired" and req.status == "pending":
            req.status = "expired"
        body: dict[str, Any] = {"state": req.status, "prompt_state": prompt.state if prompt else None}
        if req.status == "approved" and req.redirect:
            body["redirect"] = req.redirect
            spike.obs.add("oauth.redirect_handed_to_browser", request_id=req.id)
        return web.json_response(body, headers=NO_STORE)


def _pkce_ok(verifier: str, challenge: str) -> bool:
    digest = hashlib.sha256(verifier.encode()).digest()
    computed = base64.urlsafe_b64encode(digest).decode().rstrip("=")
    return secrets.compare_digest(computed, challenge)


class TokenView(HomeAssistantView):
    url = TOKEN
    name = "api:mcpguard_spike:token"
    requires_auth = False
    cors_allowed = True

    async def post(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        form = await request.post()
        grant = str(form.get("grant_type", ""))
        client_id = str(form.get("client_id", ""))
        spike.obs.add(
            "oauth.token_request",
            request=request_facts(request),
            grant_type=grant,
            client_id=client_id,
            fields=sorted(form),
            resource=form.get("resource"),
            content_type=request.content_type,
        )
        if grant == "authorization_code":
            code = str(form.get("code", ""))
            tok = spike.lookup(code, "code")
            if tok is None or tok.used or time.monotonic() > tok.expires_at:
                return self._fail(spike, "invalid_grant", "code invalid, used or expired")
            tok.used = True
            if tok.client_id != client_id:
                return self._fail(spike, "invalid_grant", "client_id mismatch")
            if str(form.get("redirect_uri", "")) != tok.redirect_uri:
                return self._fail(spike, "invalid_grant", "redirect_uri mismatch")
            if not _pkce_ok(str(form.get("code_verifier", "")), tok.code_challenge or ""):
                return self._fail(spike, "invalid_grant", "PKCE verification failed")
            return self._issue(spike, client_id, tok.family, "authorization_code")
        if grant == "refresh_token":
            value = str(form.get("refresh_token", ""))
            tok = spike.lookup(value, "refresh")
            if tok is None:
                return self._fail(spike, "invalid_grant", "unknown refresh token")
            if tok.used:
                spike.revoked_families.add(tok.family)
                spike.obs.add("oauth.refresh_reuse_revoked_family", family=tok.family)
                return self._fail(spike, "invalid_grant", "refresh token reuse")
            tok.used = True
            return self._issue(spike, tok.client_id, tok.family, "refresh_token")
        return self._fail(spike, "unsupported_grant_type", grant)

    def _fail(self, spike: SpikeData, err: str, desc: str) -> web.Response:
        spike.obs.add("oauth.token_error", error=err, description=desc)
        return _oauth_error(err, desc)

    def _issue(self, spike: SpikeData, client_id: str, family: str, via: str) -> web.Response:
        access = spike.issue("mcpg_at_", "access", client_id, family, spike.access_ttl)
        refresh = spike.issue("mcpg_rt_", "refresh", client_id, family, 90 * 86400)
        spike.obs.add(
            "oauth.token_issued", via=via, client_id=client_id, family=family,
            access=short_hash(access), expires_in=spike.access_ttl,
        )
        return web.json_response(
            {
                "access_token": access,
                "token_type": "Bearer",
                "expires_in": spike.access_ttl,
                "refresh_token": refresh,
                "scope": "mcp",
            },
            headers=NO_STORE,
        )


class RevokeView(HomeAssistantView):
    url = REVOKE
    name = "api:mcpguard_spike:revoke"
    requires_auth = False
    cors_allowed = True

    async def post(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        form = await request.post()
        value = str(form.get("token", ""))
        found = None
        for kind in ("access", "refresh"):
            if tok := spike.lookup(value, kind):
                spike.revoked_families.add(tok.family)
                found = kind
        spike.obs.add("oauth.revoke", hint=form.get("token_type_hint"), found=found)
        return web.Response(status=200, headers=NO_STORE)


class RegisterView(HomeAssistantView):
    """DCR. Exists to detect whether a client attempts it (plan says CIMD only)."""

    url = REGISTER
    name = "api:mcpguard_spike:register"
    requires_auth = False
    cors_allowed = True

    async def post(self, request: web.Request) -> web.Response:
        spike = _spike(request)
        try:
            body = await request.json()
        except ValueError:
            body = None
        spike.obs.add("oauth.dcr_attempt", request=request_facts(request), body=body, enabled=spike.dcr_enabled)
        if not spike.dcr_enabled or not isinstance(body, dict):
            return _oauth_error("invalid_client_metadata", "dynamic registration disabled", status=400)
        client_id = "dcr_" + secrets.token_urlsafe(12)
        client = Client(
            client_id=client_id,
            client_name=str(body.get("client_name") or "DCR client")[:64],
            redirect_uris=[str(u) for u in body.get("redirect_uris") or []],
            source="dcr",
        )
        spike.dcr_clients[client_id] = client
        return web.json_response(
            {
                "client_id": client_id,
                "client_name": client.client_name,
                "redirect_uris": client.redirect_uris,
                "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
            },
            status=201,
            headers=NO_STORE,
        )


VIEWS = (AuthorizeView, AuthorizeScriptView, AuthorizeStatusView, TokenView, RevokeView, RegisterView)
