"""Connections and tokens, persisted as SHA-256 hashes (plan §7.7, §16).

Restarts keep every connection logged in (M0 C4b). Wall-clock expiry, because
the data outlives the process.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import secrets
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import (
    ACCESS_TTL,
    CODE_TTL,
    DOMAIN,
    PREFIX_ACCESS,
    PREFIX_CODE,
    PREFIX_REFRESH,
    PREFIX_STATIC,
    REFRESH_TTL,
)

STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.connections"


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_secret(prefix: str) -> str:
    return prefix + secrets.token_urlsafe(32)


def new_id(prefix: str) -> str:
    return prefix + secrets.token_urlsafe(9)


@dataclass
class Connection:
    id: str
    client_id: str
    client_name: str
    profile: str
    kind: str  # "oauth" | "static"
    created_at: float
    approved_by: str | None = None
    last_used_at: float | None = None
    last_ip: str | None = None
    revoked: bool = False


@dataclass
class TokenRecord:
    kind: str  # "code" | "access" | "refresh" | "static"
    connection_id: str | None  # None for codes (the connection is created at exchange)
    expires_at: float | None  # None = until revoked (static)
    used: bool = False
    # Codes only: everything needed to create the connection at exchange time.
    extra: dict[str, Any] = field(default_factory=dict)

    def expired(self, now: float) -> bool:
        return self.expires_at is not None and now >= self.expires_at


@dataclass
class Issued:
    access_token: str
    refresh_token: str
    expires_in: int


class TokenStore:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY, private=True)
        self.connections: dict[str, Connection] = {}
        self.tokens: dict[str, TokenRecord] = {}

    # ---- persistence ------------------------------------------------------------

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        if not isinstance(data, dict):
            data = {}
        connections: dict[str, Connection] = {}
        raw_connections = data.get("connections", [])
        if isinstance(raw_connections, list):
            for raw in raw_connections:
                try:
                    conn = Connection(**raw)
                except (TypeError, KeyError):
                    continue
                connections[conn.id] = conn
        tokens: dict[str, TokenRecord] = {}
        raw_tokens = data.get("tokens", {})
        if isinstance(raw_tokens, dict):
            for digest, raw in raw_tokens.items():
                if not isinstance(digest, str) or not isinstance(raw, dict):
                    continue
                try:
                    tokens[digest] = TokenRecord(**raw)
                except (TypeError, KeyError):
                    continue
        self.connections = connections
        self.tokens = tokens
        self._prune(time.time())

    def _data(self) -> dict[str, Any]:
        return {
            "connections": [asdict(c) for c in self.connections.values()],
            # Codes are short-lived and single-use: never persisted.
            "tokens": {h: asdict(t) for h, t in self.tokens.items() if t.kind != "code"},
        }

    async def async_save(self) -> None:
        await self._store.async_save(self._data())

    async def async_remove(self) -> None:
        self.connections.clear()
        self.tokens.clear()
        await self._store.async_remove()

    @callback
    def schedule_save(self) -> None:
        self._store.async_delay_save(self._data, 5)

    def _prune(self, now: float) -> None:
        live = {c.id for c in self.connections.values() if not c.revoked}
        self.tokens = {
            h: t
            for h, t in self.tokens.items()
            if not t.expired(now) and (t.connection_id is None or t.connection_id in live)
        }

    async def async_prune(self) -> None:
        before = len(self.tokens)
        self._prune(time.time())
        if len(self.tokens) != before:
            await self.async_save()

    # ---- lookup -----------------------------------------------------------------

    def _find(self, value: str, kind: str) -> tuple[str, TokenRecord] | None:
        # Lookup is by SHA-256 of a 256-bit secret, so a timing difference in the
        # dict lookup reveals nothing usable about any stored token (§7.7).
        digest = token_hash(value)
        rec = self.tokens.get(digest)
        if rec is None or rec.kind != kind:
            return None
        return digest, rec

    def authenticate(self, bearer: str) -> Connection | None:
        """Access or static token → live connection, else None."""
        kind = "static" if bearer.startswith(PREFIX_STATIC) else "access"
        found = self._find(bearer, kind)
        if found is None:
            return None
        _, rec = found
        if rec.expired(time.time()) or rec.connection_id is None:
            return None
        conn = self.connections.get(rec.connection_id)
        if conn is None or conn.revoked:
            return None
        return conn

    @callback
    def touch(self, conn: Connection, ip: str | None) -> None:
        conn.last_used_at = time.time()
        conn.last_ip = ip
        self.schedule_save()

    # ---- codes ------------------------------------------------------------------

    def issue_code(self, **extra: Any) -> str:
        code = new_secret(PREFIX_CODE)
        self.tokens[token_hash(code)] = TokenRecord("code", None, time.time() + CODE_TTL, extra=extra)
        return code

    def consume_code(self, code: str) -> dict[str, Any] | None:
        """Single use: the record is removed whether or not the exchange then succeeds."""
        found = self._find(code, "code")
        if found is None:
            return None
        digest, rec = found
        del self.tokens[digest]
        if rec.expired(time.time()):
            return None
        return rec.extra

    # ---- connections and tokens -------------------------------------------------

    def _fire_connection_event(self, conn: Connection, change: str) -> None:
        self.hass.bus.async_fire(
            f"{DOMAIN}_connection",
            {"connection_id": conn.id, "client": conn.client_name, "change": change},
        )

    async def create_connection(
        self, *, client_id: str, client_name: str, profile: str, kind: str, approved_by: str | None
    ) -> Connection:
        conn = Connection(
            id=new_id("c_"),
            client_id=client_id,
            client_name=client_name,
            profile=profile,
            kind=kind,
            created_at=time.time(),
            approved_by=approved_by,
        )
        self.connections[conn.id] = conn
        self._fire_connection_event(conn, "created")
        return conn

    async def issue_pair(self, conn: Connection) -> Issued:
        now = time.time()
        access, refresh = new_secret(PREFIX_ACCESS), new_secret(PREFIX_REFRESH)
        self.tokens[token_hash(access)] = TokenRecord("access", conn.id, now + ACCESS_TTL)
        self.tokens[token_hash(refresh)] = TokenRecord("refresh", conn.id, now + REFRESH_TTL)
        await self.async_save()
        return Issued(access, refresh, ACCESS_TTL)

    async def issue_static(self, conn: Connection) -> str:
        value = new_secret(PREFIX_STATIC)
        self.tokens[token_hash(value)] = TokenRecord("static", conn.id, None)
        await self.async_save()
        return value

    def refresh_family(self, value: str) -> str | None:
        """Connection ID (refresh family) for a refresh token, without mutating it."""
        found = self._find(value, "refresh")
        if found is None:
            return None
        return found[1].connection_id

    async def refresh(self, value: str, client_id: str) -> tuple[Connection, Issued] | str:
        """Rotate. Returns the connection and new pair, or an error string.

        Reuse of an already-rotated refresh token revokes the whole connection (§7.7).
        """
        found = self._find(value, "refresh")
        if found is None:
            return "unknown"
        _, rec = found
        conn = self.connections.get(rec.connection_id or "")
        if conn is None or conn.revoked or rec.expired(time.time()):
            return "unknown"
        if conn.client_id != client_id:
            return "client_mismatch"
        if rec.used:
            if await self.revoke_connection(conn.id):
                self._fire_connection_event(conn, "revoked")
            return "reuse"
        rec.used = True  # kept until expiry so that reuse is detectable
        return conn, await self.issue_pair(conn)

    def token_connection(self, value: str) -> Connection | None:
        """Connection owning an access, refresh or static token, without revoking."""
        for kind in ("access", "refresh", "static"):
            if found := self._find(value, kind):
                cid = found[1].connection_id
                return self.connections.get(cid) if cid else None
        return None

    async def revoke_token(self, value: str) -> bool:
        """RFC 7009: revoking an access, refresh or static token revokes its connection's grant."""
        for kind in ("access", "refresh", "static"):
            if found := self._find(value, kind):
                cid = found[1].connection_id
                if cid and await self.revoke_connection(cid):
                    conn = self.connections.get(cid)
                    if conn is not None:
                        self._fire_connection_event(conn, "revoked")
                return True
        return False

    async def revoke_connection(self, connection_id: str) -> bool:
        conn = self.connections.get(connection_id)
        if conn is None or conn.revoked:
            return False
        conn.revoked = True
        self._prune(time.time())
        await self.async_save()
        return True

    async def set_profile(self, connection_id: str, profile: str) -> Connection | None:
        conn = self.connections.get(connection_id)
        if conn is None or conn.revoked:
            return None
        conn.profile = profile
        await self.async_save()
        return conn
