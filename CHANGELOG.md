# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses semantic versioning.

## [Unreleased] — 0.1.0 (M1 Connect and read)

### Added (M3, allow-tier control)

- `control` tool: turn on/off, brightness, colour temperature, temperature, HVAC and fan modes,
  fan speed and humidity for lights, switches, fans, climate and humidifiers. Targets may be
  entities, areas, devices, labels or floors; MCP Guard expands them (groups up to three levels)
  and calls Home Assistant only with an explicit list of allowed entity IDs, as its own user.
- Idempotency keys, a per-profile control rate limit, and values checked against each entity's
  advertised range. Actions that need approval are refused until approvals arrive (M4).

### Added

- OAuth 2.1 with PKCE S256 and Client ID Metadata Documents, with two-word phone consent for new
  connections; hashed, rotating tokens; refresh-token reuse revokes the connection.
- MCP Streamable HTTP endpoint at `/api/mcpguard/mcp` with read tools: `whoami`,
  `list_entities`, `get_state`, `get_history`, `list_areas`.
- Label-based default-deny policy with profiles, invariants and read filtering.
- Audit log written before every tool call; kill switch `switch.mcpguard_enabled`.
- Config flow with approver phones, a live test prompt and presets; options flow.
- Admin sidebar panel: Connections (requests, profiles, revoke, static tokens), Activity and
  Permissions.
- Sensors for pending approvals, the last decision and tool calls today; six repairs; redacted
  diagnostics.
- Panel status strip: agent access on/off with one-tap Turn off / Turn on, invalid-policy and
  open-repairs alerts (`mcpguard/status` WebSocket command).
- Panel "Connect a client" card with the connector URL and the Claude Code command.
- Activity: labelled record details, deny reasons in words, JSON export, and filters by
  decision, client, tool and entity.
- Permissions: search, entities grouped by domain, a "Hidden from this profile" breakdown by
  reason, and links to Home Assistant's Entities page filtered by each AI label.
- Friendly profile names in the panel.
- Black-box bypass suite (`tests/bypass/`) that fails if a plan case has neither a test nor a
  milestone; property-based normalisation tests.

### Fixed (pre-release review)

- Successful read calls are recorded as `allow`, so the panel's "Allowed" filter finds them.
- The "Lights and climate" preset asks only about smart plugs (`outlet` switches) and never
  labels configuration or diagnostic entities; on a real instance it had marked 133 device
  settings as `AI ask`. The setup preview summarises the result and lists risky rows first.
- The approver step no longer offers devices that cannot receive notifications, such as watches.
- MCP Guard's entities belong to one "MCP Guard" service device and get clear names
  ("MCP Guard Enabled"); entity IDs are unchanged.
- The panel shows Home Assistant's sidebar button on narrow screens, such as the Companion app.
- Template syntax is rejected in `list_entities`' `query` and `area` arguments, not only in
  entity IDs (B9).
- Non-ASCII entity IDs are rejected before lower-casing, so look-alikes such as the Kelvin sign
  can no longer normalise onto a real entity ID.
