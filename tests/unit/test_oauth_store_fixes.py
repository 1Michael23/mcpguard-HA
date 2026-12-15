"""RateLimiter cleanup and TokenStore static/refresh lookup fixes (§7.7, §17.2)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from homeassistant.core import HomeAssistant

from custom_components.mcpguard import runtime
from custom_components.mcpguard.const import CONF_CLIENTS, DOMAIN
from custom_components.mcpguard.runtime import RateLimiter, Runtime
from custom_components.mcpguard.store import TokenStore


def test_rate_limiter_count_does_not_create_keys() -> None:
    limiter = RateLimiter(2, 60)
    assert limiter.count("unknown") == 0
    assert limiter._hits == {}


def test_rate_limiter_sliding_window_and_expiry(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(runtime.time, "monotonic", lambda: now[0])
    limiter = RateLimiter(2, 60)
    assert limiter.hit("key")
    assert limiter.hit("key")
    assert not limiter.hit("key")
    assert limiter.count("key") == 2

    now[0] += 59.9
    assert not limiter.hit("key")
    now[0] += 0.1
    assert limiter.count("key") == 0
    assert "key" not in limiter._hits
    assert limiter.hit("key")


def test_rate_limiter_sweeps_expired_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(runtime.time, "monotonic", lambda: now[0])
    limiter = RateLimiter(5, 60)
    for i in range(100):
        assert limiter.hit(f"key-{i}")
    assert len(limiter._hits) == 100

    now[0] += 61.0
    assert limiter.hit("fresh")
    assert set(limiter._hits) == {"fresh"}


async def test_store_revokes_static_token_and_fires_event(hass: HomeAssistant) -> None:
    store = TokenStore(hass)
    await store.async_load()
    events: list[dict[str, Any]] = []
    hass.bus.async_listen(f"{DOMAIN}_connection", lambda event: events.append(dict(event.data)))
    conn = await store.create_connection(
        client_id="static",
        client_name="Agent",
        profile="claude_chat",
        kind="static",
        approved_by=None,
    )
    token = await store.issue_static(conn)
    assert store.authenticate(token) is conn
    assert store.token_connection(token) is conn
    assert await store.revoke_token(token) is True
    assert conn.revoked is True
    assert store.authenticate(token) is None
    assert events == [
        {"connection_id": conn.id, "client": "Agent", "change": "created"},
        {"connection_id": conn.id, "client": "Agent", "change": "revoked"},
    ]


async def test_store_refresh_family_lookup_does_not_mutate(hass: HomeAssistant) -> None:
    store = TokenStore(hass)
    await store.async_load()
    conn = await store.create_connection(
        client_id="https://client.example/cimd",
        client_name="Client",
        profile="claude_chat",
        kind="oauth",
        approved_by=None,
    )
    issued = await store.issue_pair(conn)
    assert store.refresh_family(issued.refresh_token) == conn.id
    assert store.refresh_family("unknown") is None
    result = await store.refresh(issued.refresh_token, "https://client.example/cimd")
    assert not isinstance(result, str)
    assert result[0] is conn


@pytest.mark.parametrize(
    "corrupt",
    [
        [],
        {"connections": "nope", "tokens": [1]},
        {
            "connections": [None, {"id": "broken"}],
            "tokens": {"digest": "bad", "digest2": {"kind": "access"}},
        },
    ],
)
async def test_store_load_ignores_corrupt_entries(hass: HomeAssistant, corrupt: Any) -> None:
    store = TokenStore(hass)
    store._store.async_load = AsyncMock(return_value=corrupt)  # type: ignore[method-assign]
    await store.async_load()
    assert store.connections == {}
    assert store.tokens == {}


def test_runtime_clients_ignores_malformed_options() -> None:
    rt = Runtime.__new__(Runtime)
    rt.entry = SimpleNamespace(
        data={},
        options={
            CONF_CLIENTS: {
                "https://good.example/cimd": {"name": "Good", "profile": "p"},
                "https://no-name.example/cimd": {"profile": "p"},
                "https://bad-type.example/cimd": "nope",
            }
        },
    )
    clients = rt.clients()
    assert clients["https://good.example/cimd"] == {"name": "Good", "profile": "p"}
    assert "https://no-name.example/cimd" not in clients
    assert "https://bad-type.example/cimd" not in clients
    assert rt.base_url == ""
    assert rt.issuer == "/api/mcpguard"
    rt.entry = SimpleNamespace(data={"external_url": None}, options={})
    assert rt.base_url == ""
