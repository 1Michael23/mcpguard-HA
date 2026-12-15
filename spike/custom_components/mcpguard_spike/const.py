"""Constants for the MCP Guard M0 spike.

The spike deliberately uses the *real* URL paths planned for mcpguard so that
route collisions (plan Q1) are tested for real. Remove the spike before
installing the real integration.
"""

from __future__ import annotations

DOMAIN = "mcpguard_spike"

BASE = "/api/mcpguard"
MCP_PATH = f"{BASE}/mcp"

# RFC 9728 path-suffixed protected resource metadata. HA core already owns
# "/.well-known/oauth-protected-resource/{resource_path:.+}" (auth/login_flow.py),
# so whether this exact route wins is check C2.
PRM_WELL_KNOWN = f"/.well-known/oauth-protected-resource{MCP_PATH}"
# Fallback location outside .well-known (check C2b). RFC 9728 lets the
# WWW-Authenticate header point anywhere.
PRM_FALLBACK = f"{BASE}/oauth-protected-resource"

# RFC 8414 path-inserted AS metadata for issuer https://<host>/api/mcpguard.
ASM_WELL_KNOWN = f"/.well-known/oauth-authorization-server{BASE}"
# Locations some clients also try; served as 404 but recorded.
OIDC_INSERTED = f"/.well-known/openid-configuration{BASE}"
OIDC_APPENDED = f"{BASE}/.well-known/openid-configuration"
ASM_APPENDED = f"{BASE}/.well-known/oauth-authorization-server"

AUTHORIZE = f"{BASE}/oauth/authorize"
AUTHORIZE_JS = f"{BASE}/oauth/authorize.js"
AUTHORIZE_STATUS = f"{BASE}/oauth/authorize/status"
TOKEN = f"{BASE}/oauth/token"
REVOKE = f"{BASE}/oauth/revoke"
REGISTER = f"{BASE}/oauth/register"  # DCR: only to detect whether clients try it

PROBE = f"{BASE}/spike/probe"
REPORT = f"{BASE}/spike/report"

CLAUDE_CHAT_CIMD = "https://claude.ai/oauth/mcp-oauth-client-metadata"
CLAUDE_CODE_CIMD = "https://claude.ai/oauth/claude-code-client-metadata"

CONF_DEVICES = "approver_devices"
CONF_ALLOWED_CLIENTS = "allowed_client_ids"
CONF_ALLOW_ANY_CLIENT = "allow_any_client"
CONF_ENABLE_DCR = "enable_dcr"
CONF_METADATA_MODE = "metadata_mode"  # "well_known" | "fallback"
CONF_ACCESS_TTL = "access_token_ttl"
CONF_PROMPT_TTL = "prompt_ttl"
CONF_AUTH_REQUIRED = "authentication_required"
# Optional override: only these HA user IDs count as approvers (C8). By default the
# owners of approver_devices are approvers.
CONF_APPROVER_USERS = "approver_user_ids"

ACTION_PREFIX = "MCPGUARD_"
APPROVE = "APPROVE"
REJECT = "REJECT"

EVENTS_TO_OBSERVE = (
    "mobile_app_notification_action",
    "mobile_app_notification_received",
    "mobile_app_notification_cleared",
    "ios.action_fired",
)

MAX_OBSERVATIONS = 2000
SUPPORTED_PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26")
