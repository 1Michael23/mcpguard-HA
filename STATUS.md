# Status

Last updated 2026-12-15. Branch `m1-connect-and-read` (no remote yet).

## Where we are

- **M0 spike: done.** Results in `spike/README.md` §5, folded into the plan (`mcpguard-ha-plan.md`, Draft v2).
- **M1 Connect and read: backend done, panel and real-instance test outstanding.** Commit `2db424b`.
  - OAuth 2.1 + PKCE, CIMD only, two-word phone consent; tokens persisted as hashes, refresh rotation, reuse revokes the connection.
  - MCP endpoint (hand-written JSON-RPC); `server/discover` → `-32601`.
  - Read tools: `whoami`, `list_entities`, `get_state`, `get_history`, `list_areas`.
  - Policy engine (labels, tiers, invariants), read filter, audit log, kill switch.
  - Config flow (URL, approver phones, live test prompt, preset, preview); options flow.
  - Admin WebSocket commands; repairs `policy_invalid`, `builtin_mcp_enabled`, `metadata_fallback`.
  - 91 tests passing; ruff, `ruff format` and mypy clean.
  - Bypass cases covered: B1–B3, B9, B14, B16, B17, B20–B29.

Run checks: `nix develop -c sh -c 'ruff check custom_components tests && mypy custom_components && pytest tests -q'`

## Next

1. **Panel v1** (Connections, Activity, Permissions): Lit + TypeScript + Vite per §19. Needs Node added to `flake.nix`.
2. **Real-instance test (M1 acceptance):**
   - Remove the spike first: it owns the same URLs (`spike/README.md` §4.3).
   - Install `custom_components/mcpguard`, run setup.
   - Connect from claude.ai and from Claude Code through Nabu Casa; read entities.
   - Restart HA mid-chat: claude.ai must carry on without reconnecting.
   - Check Claude desktop (Q11).
3. **Open decisions:**
   - Connection requests and the CIMD cache are kept in memory, not in `.storage` as §16 says. Either persist them or update the plan.
4. **Smaller gaps:**
   - Add `hypothesis` to the dev shell; write the property-based normalisation tests (§20.1).
   - README, SECURITY.md, CHANGELOG.md, LICENSE.
5. **Then:** M2 bypass suite (remaining cases), M3 `control` with target expansion and idempotency.

## Carried from M0, still untested

- Android: approval round trip, `authenticationRequired`, delivery receipts (Q9).
- Tap from a phone owned by a non-approver HA user (C8 / Q10): must pass before M4.
