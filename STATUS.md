# Status

Last updated 2026-12-15. Branch `m1-connect-and-read` (no remote yet).

## Where we are

- **M0 spike: done.** Results in `spike/README.md` §5, folded into the plan (`mcpguard-ha-plan.md`, Draft v2).
- **M1 Connect and read: backend and panel v1 done, real-instance test outstanding.**
  - OAuth 2.1 + PKCE, CIMD only, two-word phone consent; tokens persisted as hashes, refresh rotation, reuse revokes the connection; OAuth and refresh-family rate limits; exact resource matching; machine-readable OAuth errors.
  - MCP endpoint (hand-written JSON-RPC); `server/discover` → `-32601`; unknown/unavailable tools → JSON-RPC `-32602`; `Cache-Control: no-store` on every response.
  - Read tools: `whoami`, `list_entities`, `get_state`, `get_history`, `list_areas`; `get_state` enforces the 20-ID limit after comma-splitting normalisation.
  - Policy engine (labels, tiers, invariants, deep profile inheritance, strict HH:MM quiet hours), read filter, audit log with pre-action flush and safe denial if the store write fails, kill switch.
  - Config flow (URL, approver phones, live test prompt, preset, preview); options flow.
  - Admin WebSocket commands including `mcpguard/profiles/list` and `mcpguard/subscribe`; static tokens restricted to no-ask-tier profiles; static connections cannot be moved to ask-tier profiles.
  - Panel v1 (Connections, Activity, Permissions): Lit + TypeScript + Vite bundle served by the integration, registered as an admin `panel_custom` sidebar panel, native Home Assistant components/theme tokens, live updates via `mcpguard/subscribe`; static token creation, connection requests, profile changes, revoke confirmation, audit filter, and per-profile policy preview.
  - Repairs: `policy_invalid`, `builtin_mcp_enabled`, `metadata_fallback`, `no_approvers`, `no_external_url`, `unsupported_ha`; PRM route ownership is checked (not just the path).
  - Entities: kill switch plus `sensor.mcpguard_pending`, `sensor.mcpguard_last_decision`, `sensor.mcpguard_calls_today`.
  - Diagnostics with secret/entity redaction.
  - Review hardening: strict loopback/PKCE/CIMD input checks, malformed-form and unexpected JSON-RPC error handling, hardened broker nonce/receipt/terminal-state handling, live-subscription reload cleanup, ETag caching and executor asset reads, config-flow validation/state preservation, and store/audit corruption resilience.
  - 234 tests passing; ruff, `ruff format`, `mypy custom_components`, and `mypy --strict custom_components/mcpguard` clean; frontend `tsc --noEmit` and Vite build clean.
  - Bypass cases covered: B1–B3, B9, B14, B16, B17, B20–B29.

Run checks:

`nix develop -c sh -c 'ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components && mypy --strict custom_components/mcpguard && pytest tests -q'`

`nix develop -c sh -c 'cd frontend && npm run check && npm run build'`

## Next

1. **Real-instance test (M1 acceptance):**
   - Remove the spike first: it owns the same URLs (`spike/README.md` §4.3).
   - Install `custom_components/mcpguard`, run setup.
   - Connect from claude.ai and from Claude Code through Nabu Casa; read entities.
   - Restart HA mid-chat: claude.ai must carry on without reconnecting.
   - Check Claude desktop (Q11).
2. **Open decisions:**
   - Connection requests and the CIMD cache are kept in memory, not in `.storage` as §16 says. Either persist them or update the plan.
   - Dev shell currently runs HA 2026.12.1 while `hacs.json`/plan target 2026.12.2+; real-instance M1 test will run on 2026.12.2+.
3. **Smaller gaps:**
   - Add `hypothesis` to the dev shell; write the property-based normalisation tests (§20.1).
   - README, SECURITY.md, CHANGELOG.md, LICENSE.
   - Options flow profile mapping/scripts allowlist/clients/import-export (§14.2) remain for M3+; proposal approval UI for M4.
4. **Then:** M2 bypass suite (remaining cases), M3 `control` with target expansion and idempotency.

## Carried from M0, still untested

- Android: approval round trip, `authenticationRequired`, delivery receipts (Q9).
- Tap from a phone owned by a non-approver HA user (C8 / Q10): must pass before M4.
