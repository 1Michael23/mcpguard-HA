"""Constants for MCP Guard (plan §7.2, §9.12, §10.4)."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "mcpguard"
NAME: Final = "MCP Guard"
VERSION: Final = "0.1.1"
MIN_HA_VERSION: Final = "2026.12.2"  # §17.4
APPROVER_REPORT_DAYS: Final = 14  # §14.7 no_approvers

# ---- HTTP paths (§7.2) --------------------------------------------------------

BASE: Final = "/api/mcpguard"
MCP_PATH: Final = f"{BASE}/mcp"
PRM_WELL_KNOWN: Final = f"/.well-known/oauth-protected-resource{MCP_PATH}"
PRM_FALLBACK: Final = f"{BASE}/oauth-protected-resource"
ASM_WELL_KNOWN: Final = f"/.well-known/oauth-authorization-server{BASE}"
AUTHORIZE: Final = f"{BASE}/oauth/authorize"
AUTHORIZE_JS: Final = f"{BASE}/oauth/authorize.js"
AUTHORIZE_STATUS: Final = f"{BASE}/oauth/authorize/status"
TOKEN: Final = f"{BASE}/oauth/token"
REVOKE: Final = f"{BASE}/oauth/revoke"
COOKIE_PATH: Final = f"{BASE}/oauth"

# ---- Clients (§7.4) -----------------------------------------------------------

CLAUDE_CHAT_CIMD: Final = "https://claude.ai/oauth/mcp-oauth-client-metadata"
CLAUDE_CODE_CIMD: Final = "https://claude.ai/oauth/claude-code-client-metadata"
CLAUDE_CALLBACK: Final = "https://claude.ai/api/mcp/auth_callback"

DEFAULT_CLIENTS: Final[dict[str, dict[str, str]]] = {
    CLAUDE_CHAT_CIMD: {"name": "Claude chat", "profile": "claude_chat"},
    CLAUDE_CODE_CIMD: {"name": "Claude Code", "profile": "claude_code"},
}

# ---- Tokens (§7.7) -------------------------------------------------------------

PREFIX_CODE: Final = "mcpg_ac_"
PREFIX_ACCESS: Final = "mcpg_at_"
PREFIX_REFRESH: Final = "mcpg_rt_"
PREFIX_STATIC: Final = "mcpg_st_"

CODE_TTL: Final = 60
ACCESS_TTL: Final = 3600
REFRESH_TTL: Final = 90 * 86400
SCOPE: Final = "mcp"

# ---- Connection requests (§7.6) ---------------------------------------------

MAX_OPEN_REQUESTS: Final = 3
REQUEST_TTL: Final = 600
COOKIE_NAME: Final = "mcpg_bind"

# ---- Approvals (§13) -----------------------------------------------------------

ACTION_PREFIX: Final = "MCPGUARD_"
EVENT_ACTION: Final = "mobile_app_notification_action"
EVENT_RECEIVED: Final = "mobile_app_notification_received"
DEFAULT_EXPIRY: Final = 300

# ---- Config entry keys -------------------------------------------------------

CONF_APPROVER_DEVICES: Final = "approver_devices"  # mobile_app config entry ids
CONF_PANEL_APPROVERS: Final = "panel_approvers"  # HA user ids
CONF_PROFILES: Final = "profiles"
CONF_LIMITS: Final = "limits"
CONF_APPROVALS: Final = "approvals"
CONF_CLIENTS: Final = "clients"  # client_id -> {"name", "profile"}
CONF_LABELS: Final = "labels"  # role -> label_id
CONF_SYSTEM_USER: Final = "system_user_id"  # §7.9, in entry data
CONF_EXTERNAL_URL: Final = "external_url"

# Label roles (§10.2). Values are the label *names* the config flow creates.
LABEL_READ: Final = "ai_read"
LABEL_CONTROL: Final = "ai_control"
LABEL_ASK: Final = "ai_ask"
LABEL_NEVER: Final = "ai_never"
LABEL_PROTECTED: Final = "ai_protected"
LABEL_ANYTIME: Final = "ai_anytime"  # §10.8: reachable while a connection is locked; never widens policy
LABEL_NAMES: Final[dict[str, str]] = {
    LABEL_READ: "AI read",
    LABEL_CONTROL: "AI control",
    LABEL_ASK: "AI ask",
    LABEL_NEVER: "AI never",
    LABEL_PROTECTED: "AI protected",
    LABEL_ANYTIME: "AI anytime",
}

# ---- Access modes (§10.8) -------------------------------------------------------

MODE_OPEN: Final = "open"
MODE_LOCKED: Final = "locked"  # default: connections need an unlock tap; until then only AI anytime
MODE_QUIET: Final = "quiet"  # every connection locked, nothing is sent to phones
MODES: Final = (MODE_OPEN, MODE_LOCKED, MODE_QUIET)
UNLOCK_COOLDOWN: Final = 1800  # s without a new unlock prompt after "Not now" or expiry

# ---- Policy (§10.4) -------------------------------------------------------------

ALWAYS_DENIED_DOMAINS: Final = frozenset(
    {
        "alarm_control_panel",
        "automation",
        "backup",
        "button",
        "camera",
        "conversation",
        "counter",
        "device_tracker",
        "event",
        "hassio",
        "homeassistant",
        "image",
        "input_boolean",
        "input_button",
        "input_datetime",
        "input_number",
        "input_select",
        "input_text",
        "lock",
        "mcpguard",
        "mqtt",
        "notify",
        "person",
        "python_script",
        "pyscript",
        "recorder",
        "rest_command",
        "scene",
        "script",
        "shell_command",
        "siren",
        "system_log",
        "timer",
        "tts",
        "update",
        "valve",
        "zone",
    }
)
DENIED_COVER_CLASSES: Final = frozenset({"garage", "gate", "door"})

# ---- Fixed texts (§9.12) -------------------------------------------------------

TEXT: Final[dict[str, str]] = {
    "deny": "Blocked by policy. Do not retry through other tools; explain this to the user.",
    "pending": (
        "Waiting for approval on the owner's phone. Ask the user to check their phone, then call get_proposal."
    ),
    "quiet": (
        "The owner is unavailable (quiet mode); only some entities can be used now. Tell the user; do not retry."
    ),
    "locked": (
        "MCP Guard is locked for this client, so only some entities can be used. The owner can unlock it from "
        "their phone or in Home Assistant; tell the user and try again after they do."
    ),
    "disabled": "MCP Guard is switched off by the owner.",
    "rate_limited": "Too many requests. Wait before trying again.",
    # Until proposals exist (M4), an action that needs approval is refused, never run.
    "needs_approval": (
        "This action needs the owner's approval, which this version of MCP Guard cannot request yet. "
        "Explain this to the user; they can do it in Home Assistant themselves."
    ),
}

SERVER_INSTRUCTIONS: Final = (
    "You are connected to MCP Guard for Home Assistant. Call `whoami` first to see what you "
    "may do. Some actions need the owner's approval on their phone: when a tool returns "
    "`pending`, tell the user to check their phone, then call `get_proposal`. If a call is "
    "denied by policy, do not try to achieve the same effect with other tools; explain the "
    "denial to the user."
)

# ---- Limits (§8.1, §17.2) -------------------------------------------------------

MAX_BODY: Final = 64 * 1024
MAX_RESPONSE_CHARS: Final = 100_000
CIMD_MAX_BYTES: Final = 64 * 1024
CIMD_CACHE_TTL: Final = 86400
