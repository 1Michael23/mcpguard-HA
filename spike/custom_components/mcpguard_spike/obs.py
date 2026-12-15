"""Observation log: everything the spike learns, persisted and served by the report view.

Secrets are never stored: tokens and nonces are reduced to a short hash.
"""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
import hashlib
import logging
from typing import Any

from aiohttp import web

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN, MAX_OBSERVATIONS

_LOGGER = logging.getLogger(__name__)

REDACT_HEADERS = {"authorization", "cookie", "set-cookie", "x-ha-access"}


def short_hash(value: str | None) -> str | None:
    if not value:
        return None
    return "h:" + hashlib.sha256(value.encode()).hexdigest()[:10]


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _is_cloud_request() -> bool | None:
    try:
        from hass_nabucasa import remote  # noqa: PLC0415

        return bool(remote.is_cloud_request.get())
    except Exception:  # noqa: BLE001
        return None


def request_facts(request: web.Request) -> dict[str, Any]:
    """Facts about an incoming request relevant to Q6 (client IP) and routing."""
    headers: dict[str, str] = {}
    for key, value in request.headers.items():
        lk = key.lower()
        if lk == "authorization":
            scheme, _, cred = value.partition(" ")
            headers[key] = f"{scheme} {cred[:8]}… {short_hash(cred)}"
        elif lk in REDACT_HEADERS:
            headers[key] = f"[redacted {len(value)} chars]"
        else:
            headers[key] = value[:300]
    peer = None
    if request.transport is not None:
        peer = request.transport.get_extra_info("peername")
    return {
        "method": request.method,
        "path": request.path,
        "query": {k: v[:300] for k, v in request.query.items()},
        "remote": request.remote,
        "peername": list(peer) if isinstance(peer, tuple) else peer,
        "is_cloud_request": _is_cloud_request(),
        "scheme": request.scheme,
        "host": request.host,
        "headers": headers,
    }


class Observations:
    """Ring buffer of observations, persisted with HA's Store."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._items: deque[dict[str, Any]] = deque(maxlen=MAX_OBSERVATIONS)
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.observations")
        self.facts: dict[str, Any] = {}

    async def async_load(self) -> None:
        data = await self._store.async_load()
        if data:
            self._items.extend(data.get("items", []))

    @callback
    def add(self, kind: str, **data: Any) -> dict[str, Any]:
        item = {"ts": now_iso(), "kind": kind, **data}
        self._items.append(item)
        _LOGGER.info("observation %s: %s", kind, {k: v for k, v in data.items() if k != "request"})
        self._store.async_delay_save(self._data, 2)
        return item

    def _data(self) -> dict[str, Any]:
        return {"items": list(self._items)}

    @callback
    def clear(self) -> None:
        self._items.clear()
        self._store.async_delay_save(self._data, 0)

    def items(self, kind_prefix: str | None = None) -> list[dict[str, Any]]:
        if kind_prefix is None:
            return list(self._items)
        return [i for i in self._items if i["kind"].startswith(kind_prefix)]

    def kinds(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self._items:
            counts[item["kind"]] = counts.get(item["kind"], 0) + 1
        return counts
