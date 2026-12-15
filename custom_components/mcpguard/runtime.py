"""Runtime state shared by the HTTP views, tools, WebSocket commands and entities."""

from __future__ import annotations

from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, callback

from .approvals.broker import Broker
from .audit import AuditLog
from .const import (
    BASE,
    CONF_CLIENTS,
    CONF_EXTERNAL_URL,
    DEFAULT_CLIENTS,
    DOMAIN,
    MCP_PATH,
    MODE_LOCKED,
    PRM_FALLBACK,
    PRM_WELL_KNOWN,
)
from .policy.engine import Policy, Profile
from .store import TokenStore

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .http.oauth import ConnRequest

_LOGGER = logging.getLogger(__name__)


class RateLimiter:
    """Sliding-window counter per key."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = {}
        self._next_sweep = 0.0

    @staticmethod
    def _prune(q: deque[float], now: float, window: float) -> None:
        while q and now - q[0] >= window:
            q.popleft()

    def _sweep(self, now: float) -> None:
        """Drop keys whose hits have all expired (amortised, at most once per window)."""
        if now < self._next_sweep:
            return
        self._next_sweep = now + self.window
        cutoff = now - self.window
        stale = [key for key, q in self._hits.items() if not q or q[-1] <= cutoff]
        for key in stale:
            del self._hits[key]

    def hit(self, key: str) -> bool:
        """Record a hit. Returns False if the key is over its limit (hit not recorded)."""
        now = time.monotonic()
        self._sweep(now)
        q = self._hits.get(key)
        if q is None:
            if self.limit <= 0:
                return False
            q = deque()
            self._hits[key] = q
        self._prune(q, now, self.window)
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True

    def count(self, key: str) -> int:
        now = time.monotonic()
        q = self._hits.get(key)
        if q is None:
            return 0
        self._prune(q, now, self.window)
        if not q:
            del self._hits[key]
            return 0
        return len(q)


# §9.6: a repeated idempotency key returns the first result for this long.
IDEMPOTENCY_SECONDS = 600
IDEMPOTENCY_MAX = 1000


@dataclass
class IdempotentCall:
    args_hash: str
    expires: float
    # (structuredContent, audit decision); None while the first call is still running.
    result: tuple[dict[str, Any], str | None] | None = None


class IdempotencyCache:
    """First result per (connection, key), in memory, for IDEMPOTENCY_SECONDS (B19)."""

    def __init__(self) -> None:
        self._calls: OrderedDict[str, IdempotentCall] = OrderedDict()

    def get(self, key: str) -> IdempotentCall | None:
        now = time.monotonic()
        while self._calls:
            oldest = next(iter(self._calls.values()))
            if oldest.expires > now and len(self._calls) <= IDEMPOTENCY_MAX:
                break
            self._calls.popitem(last=False)
        return self._calls.get(key)

    def start(self, key: str, args_hash: str) -> IdempotentCall:
        entry = IdempotentCall(args_hash, time.monotonic() + IDEMPOTENCY_SECONDS)
        self._calls[key] = entry
        return entry

    def forget(self, key: str) -> None:
        self._calls.pop(key, None)


@dataclass
class CimdEntry:
    doc: dict[str, Any]
    fetched_at: float


@dataclass
class Runtime:
    hass: HomeAssistant
    entry: ConfigEntry
    store: TokenStore
    audit: AuditLog
    broker: Broker
    policy: Policy | None  # None = invalid options: deny everything (I8)
    policy_error: str | None = None
    enabled: bool = True
    metadata_fallback: bool = False
    requests: dict[str, ConnRequest] = field(default_factory=dict)
    cimd_cache: dict[str, CimdEntry] = field(default_factory=dict)
    # §17.2. MCP and token traffic is keyed by token/connection/client, never by IP:
    # hosted Claude clients rotate egress addresses per request (M0 C9).
    limit_authorize_ip: RateLimiter = field(default_factory=lambda: RateLimiter(10, 3600))
    limit_token_client: RateLimiter = field(default_factory=lambda: RateLimiter(30, 60))
    limit_token_family: RateLimiter = field(default_factory=lambda: RateLimiter(30, 60))
    limit_mcp_conn: RateLimiter = field(default_factory=lambda: RateLimiter(60, 60))
    limit_read_conn: RateLimiter = field(default_factory=lambda: RateLimiter(60, 60))
    failed_auth: RateLimiter = field(default_factory=lambda: RateLimiter(100, 600))
    # Per profile; the limit follows policy.limits.control_calls_per_hour at each call.
    limit_control_profile: RateLimiter = field(default_factory=lambda: RateLimiter(30, 3600))
    idempotency: IdempotencyCache = field(default_factory=IdempotencyCache)
    _last_notice: dict[str, float] = field(default_factory=dict)
    enabled_listeners: list[Callable[[], None]] = field(default_factory=list)
    # §10.8 access mode and per-connection unlocks, in memory: a restart re-locks (a policy save keeps them).
    mode: str = MODE_LOCKED
    mode_listeners: list[Callable[[], None]] = field(default_factory=list)
    unlocked: dict[str, float] = field(default_factory=dict)  # connection id -> monotonic expiry
    unlock_prompts: dict[str, str] = field(default_factory=dict)  # connection id -> prompt id ("" = sending)
    unlock_cooldown: dict[str, float] = field(default_factory=dict)  # connection id -> monotonic end

    # ---- URLs: from configuration, never from the request Host header (§7.3) ----

    @property
    def base_url(self) -> str:
        value = self.entry.data.get(CONF_EXTERNAL_URL)
        return value.strip().rstrip("/") if isinstance(value, str) else ""

    @property
    def issuer(self) -> str:
        return self.base_url + BASE

    @property
    def resource(self) -> str:
        return self.base_url + MCP_PATH

    @property
    def resource_metadata_url(self) -> str:
        return self.base_url + (PRM_FALLBACK if self.metadata_fallback else PRM_WELL_KNOWN)

    # ---- clients and profiles -----------------------------------------------------

    def clients(self) -> dict[str, dict[str, str]]:
        """Allowlisted client IDs → {name, profile} (§7.4)."""
        raw = self.entry.options.get(CONF_CLIENTS, {})
        extra: dict[str, dict[str, str]] = {}
        if isinstance(raw, dict):
            for client_id, config in raw.items():
                if not isinstance(client_id, str) or not isinstance(config, dict):
                    continue
                name, profile = config.get("name"), config.get("profile")
                if isinstance(name, str) and name and isinstance(profile, str) and profile:
                    extra[client_id] = {"name": name, "profile": profile}
        return {**DEFAULT_CLIENTS, **extra}

    def profile(self, name: str) -> Profile | None:
        if self.policy is None:
            return None
        return self.policy.profiles.get(name)

    # ---- kill switch ----------------------------------------------------------------

    @callback
    def set_enabled(self, value: bool) -> None:
        self.enabled = value
        for listener in list(self.enabled_listeners):
            listener()

    # ---- owner notices, at most one per key per hour ----------------------------

    @callback
    def notice(self, key: str, title: str, message: str) -> None:
        now = time.monotonic()
        if now - self._last_notice.get(key, -1e9) < 3600:
            return
        self._last_notice[key] = now
        _LOGGER.warning("%s: %s", title, message)
        persistent_notification.async_create(self.hass, message, title=title, notification_id=f"{DOMAIN}_{key}")
