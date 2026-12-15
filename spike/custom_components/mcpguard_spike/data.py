"""Shared runtime state for the spike (all in memory; restart = tokens gone)."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import hmac
import secrets
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import (
    BASE,
    CONF_ACCESS_TTL,
    CONF_ALLOW_ANY_CLIENT,
    CONF_ALLOWED_CLIENTS,
    CONF_ENABLE_DCR,
    CONF_METADATA_MODE,
    MCP_PATH,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
)
from .obs import Observations
from .prompts import PromptBroker


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_token(prefix: str) -> str:
    return prefix + secrets.token_urlsafe(32)


@dataclass
class Client:
    client_id: str
    client_name: str
    redirect_uris: list[str]
    source: str  # "cimd" | "dcr"


@dataclass
class ConnRequest:
    id: str
    words: str
    binding_hash: str
    client: Client
    redirect_uri: str
    code_challenge: str
    state: str | None
    scope: str | None
    resource: str | None
    prompt_id: str | None = None
    status: str = "pending"  # pending | approved | rejected | expired
    redirect: str | None = None
    status_logged: bool = False


@dataclass
class Token:
    kind: str  # code | access | refresh
    client_id: str
    family: str
    expires_at: float
    redirect_uri: str | None = None
    code_challenge: str | None = None
    used: bool = False


@dataclass
class SpikeData:
    hass: HomeAssistant
    conf: dict[str, Any]
    obs: Observations
    broker: PromptBroker
    requests: dict[str, ConnRequest] = field(default_factory=dict)
    tokens: dict[str, Token] = field(default_factory=dict)  # by token hash
    dcr_clients: dict[str, Client] = field(default_factory=dict)
    revoked_families: set[str] = field(default_factory=set)

    # ---- URLs: from configuration, never from the request Host header ----

    def base_url(self) -> str:
        if override := self.conf.get("base_url"):
            return str(override).rstrip("/")
        try:
            from homeassistant.components import cloud  # noqa: PLC0415

            return cloud.async_remote_ui_url(self.hass)
        except Exception:  # noqa: BLE001
            pass
        try:
            return get_url(self.hass, allow_internal=False, allow_ip=False)
        except NoURLAvailableError:
            return get_url(self.hass)

    def issuer(self) -> str:
        return self.base_url() + BASE

    def resource(self) -> str:
        return self.base_url() + MCP_PATH

    def resource_metadata_url(self) -> str:
        path = PRM_FALLBACK if self.conf[CONF_METADATA_MODE] == "fallback" else PRM_WELL_KNOWN
        return self.base_url() + path

    # ---- clients ----

    def client_allowed(self, client_id: str) -> bool:
        if client_id in self.dcr_clients:
            return True
        if self.conf[CONF_ALLOW_ANY_CLIENT]:
            return client_id.startswith("https://")
        return client_id in self.conf[CONF_ALLOWED_CLIENTS]

    @property
    def dcr_enabled(self) -> bool:
        return bool(self.conf[CONF_ENABLE_DCR])

    @property
    def access_ttl(self) -> int:
        return int(self.conf[CONF_ACCESS_TTL])

    # ---- tokens ----

    def issue(self, prefix: str, kind: str, client_id: str, family: str, ttl: float, **extra: Any) -> str:
        value = new_token(prefix)
        self.tokens[token_hash(value)] = Token(
            kind=kind, client_id=client_id, family=family, expires_at=time.monotonic() + ttl, **extra
        )
        return value

    def lookup(self, value: str, kind: str) -> Token | None:
        digest = token_hash(value)
        for known, tok in self.tokens.items():
            if hmac.compare_digest(known, digest) and tok.kind == kind:
                if tok.family in self.revoked_families:
                    return None
                return tok
        return None

    def valid_access(self, value: str) -> Token | None:
        tok = self.lookup(value, "access")
        if tok is None or time.monotonic() > tok.expires_at:
            return None
        return tok
