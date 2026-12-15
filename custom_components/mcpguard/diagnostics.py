"""Redacted diagnostics for MCP Guard (plan §14.8, §17.3)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
import re
import time
from typing import Any, cast

from homeassistant.components.diagnostics import REDACTED
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .runtime import Runtime

SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "binding_hash",
        "client_ip",
        "code_challenge",
        "code_hash",
        "code_verifier",
        "cookie",
        "ip",
        "ip_address",
        "last_ip",
        "nonce",
        "nonce_hash",
        "password",
        "remote",
        "remote_addr",
        "remote_ip",
        "secret",
        "secret_hash",
        "source_ip",
        "token",
        "token_hash",
        "token_hashes",
        "tokens",
        "words",
        "access_token",
        "refresh_token",
        "static_token",
    }
)
ENTITY_KEYS = frozenset(
    {
        "entities",
        "entity",
        "entity_id",
        "entity_ids",
        "entity_name",
        "friendly_name",
        "resolved_entities",
    }
)
SENSITIVE_PARTS = ("token", "nonce", "secret", "password", "hash")
TOKEN_VALUE = re.compile(r"mcpg_[a-z]{2}_[A-Za-z0-9_-]+")
ENTITY_VALUE = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
HEX_HASH = re.compile(r"^[0-9a-fA-F]{64}$")


def _redact(value: Any, *, key: str | None = None) -> Any:
    if key is not None:
        lowered = key.lower()
        if lowered == "tokens" and isinstance(value, Mapping) and all(isinstance(item, int) for item in value.values()):
            return {str(k): v for k, v in value.items()}
        if (
            lowered in SENSITIVE_KEYS
            or lowered in ENTITY_KEYS
            or any(part in lowered for part in SENSITIVE_PARTS)
            or lowered in ("args", "ha_result")
        ):
            return REDACTED
    if isinstance(value, str):
        if TOKEN_VALUE.search(value) or ENTITY_VALUE.fullmatch(value) or HEX_HASH.fullmatch(value):
            return REDACTED
        return value
    if isinstance(value, Mapping):
        return {str(k): _redact(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_redact(item) for item in value]
    return value


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry[Runtime]) -> dict[str, Any]:
    """Return options, counts and recent decisions with secrets redacted."""
    rt = entry.runtime_data
    connections = [asdict(connection) for connection in rt.store.connections.values()]
    token_counts: dict[str, int] = {}
    for token in rt.store.tokens.values():
        token_counts[token.kind] = token_counts.get(token.kind, 0) + 1
    requests = [
        {
            "id": request.id,
            "client": request.client_name,
            "client_id": request.client_id,
            "profile": request.profile,
            "status": request.status,
            "prompt_id": request.prompt_id,
            "created": request.created,
        }
        for request in rt.requests.values()
    ]
    prompts = [
        {
            "id": prompt.id,
            "kind": prompt.kind,
            "state": prompt.state,
            "created_at": prompt.created_at,
            "expires_in": max(0, round(prompt.expires_at - time.monotonic())),
        }
        for prompt in rt.broker.prompts.values()
    ]
    result = {
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "options": dict(entry.options),
        "policy": {
            "valid": rt.policy is not None,
            "error": rt.policy_error,
            "enabled": rt.enabled,
            "metadata_fallback": rt.metadata_fallback,
        },
        "counts": {
            "connections": len(connections),
            "active_connections": sum(1 for connection in rt.store.connections.values() if not connection.revoked),
            "tokens": dict(sorted(token_counts.items())),
            "requests": len(rt.requests),
            "pending_requests": sum(1 for request in rt.requests.values() if request.status == "pending"),
            "prompts": len(rt.broker.prompts),
            "open_prompts": sum(1 for prompt in rt.broker.prompts.values() if prompt.open),
            "audit_records": len(rt.audit.records),
        },
        "connections": connections,
        "requests": requests,
        "prompts": prompts,
        "recent_decisions": rt.audit.query(limit=50),
    }
    return cast(dict[str, Any], _redact(result))
