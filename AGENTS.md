# AGENTS.md

Project knowledge for coding agents working on `mcpguard-ha`.

## What this is

A Home Assistant custom integration (`custom_components/mcpguard`) that acts as the
only door between AI agents and Home Assistant: a permission and approval gateway
with OAuth 2.1 + PKCE + CIMD, phone approvals, a default-deny label policy, an MCP
Streamable HTTP endpoint, an audit log, and a kill switch.

## Sources of truth

- `mcpguard-ha-plan.md` — the specification (Draft v2, 15 Dec 2026; target HA
  2026.12.2+). It defines architecture, invariants, milestones and acceptance
  criteria. Some details are aspirational or stale; see "Current state and gotchas".
- `STATUS.md` — current progress, next steps and carried-over M0 checks. Read it
  before starting work and update it when milestone state changes.
- `spike/README.md` — M0 spike assumptions and real-instance results. The spike is
  a throwaway reference; do not build M1+ features into `spike/`.

If implementation and plan disagree, decide which is right, then update the plan or
the code so they agree. Do not silently leave a new deviation undocumented.

## Common commands

Run all checks from the repo root with the Nix dev shell:

```sh
nix develop -c sh -c 'ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components && mypy --strict custom_components/mcpguard && pytest tests -q'
```

Panel checks and rebuild (commit the rebuilt `custom_components/mcpguard/panel/mcpguard-panel.js`):

```sh
nix develop -c sh -c 'cd frontend && npm run check && npm run build'
```

Useful variants:

```sh
nix develop -c ruff check custom_components tests
nix develop -c ruff format --check custom_components tests
nix develop -c mypy custom_components
nix develop -c mypy --strict custom_components/mcpguard
nix develop -c pytest tests -q
```

The dev shell runs Home Assistant **2026.12.1**; `hacs.json` and the plan target
**2026.12.2+**. Keep that mismatch in mind when testing APIs.

`ha-spike` / `spike-smoke` in `flake.nix` are for the M0 spike only. They own the
same OAuth/MCP URLs as the integration (`spike/README.md` §4.3); remove the spike
before running a real-instance test of `mcpguard`.

## Repository layout

- `custom_components/mcpguard/__init__.py` — entry setup, system user, view and
  broker wiring, housekeeping, startup repairs.
- `const.py`, `runtime.py`, `store.py` — constants, runtime state/rate limiters,
  hashed OAuth token/connection persistence (`mcpguard.connections`).
- `http/oauth.py` — PRM/ASM metadata, authorize page/script/status, token and
  revoke endpoints, CIMD fetching and redirect allowlisting.
- `http/mcp_view.py`, `mcp/protocol.py`, `mcp/tools.py` — MCP HTTP endpoint,
  JSON-RPC dispatch, and tool schemas/handlers (currently read tools only:
  `whoami`, `list_entities`, `get_state`, `get_history`, `list_areas`).
- `policy/` — schema/options validation, default profiles, presets, policy engine,
  target resolution, facts builder, read filtering.
- `approvals/broker.py`, `approvals/words.py` — mobile notification prompts,
  two-word codes, action/receipt handling, panel decisions, expiry.
- `audit.py` — ring-buffer audit store (`mcpguard.audit`), redaction, JSON log
  lines and querying.
- `config_flow.py`, `websocket.py`, `switch.py`, `sensor.py`, `diagnostics.py` —
  setup/options UI, admin WebSocket API, kill switch and status sensors, and
  redacted diagnostics.
- `panel/__init__.py` — registers the admin `panel_custom` sidebar panel and
  serves the prebuilt bundle at `/api/mcpguard/panel/mcpguard-panel.js`.
- `frontend/` — Lit + TypeScript panel source (`src/mcpguard-panel.ts`) built by
  Vite to `custom_components/mcpguard/panel/mcpguard-panel.js`. It uses native
  Home Assistant components/theme CSS variables and loads no external network
  resources.
- `tests/` — unit and integration tests. `spike/` is excluded from the main test
  and lint commands.

## Conventions

- Python >=3.13 (`ruff target-version = "py313"`, mypy `python_version = "3.14"`).
- Ruff line length 120, selected rules in `pyproject.toml`; keep imports sorted
  with Home Assistant imports in their own section.
- Use `probatio as vol` (HA's current validation library), **not** voluptuous.
- `mypy --strict custom_components/mcpguard` passes and should stay clean along
  with normal `mypy custom_components`.
- Frontend code is strict TypeScript (`npm run check`) and bundled by Vite
  (`npm run build`); no runtime dependencies beyond Lit, and no external network
  requests from the panel. `frontend/node_modules/` is ignored.
- Tests use `asyncio_mode=auto`; integration tests use the harness in
  `tests/conftest.py` (fake mobile-app notification capture, patched CIMD, OAuth
  connect helper, RPC/tap helpers). Lingering timers are tolerated in tests.
- Home Assistant integration conventions apply: async everywhere possible, use
  HA registries/helpers, keep `strings.json` and `translations/en.json` in sync,
  and declare required dependencies in `manifest.json`.

## Security and protocol invariants (do not regress)

- **Default deny.** Policy is label-based (`AI read/control/ask/never/protected`);
  MCP Guard's own entities (`platform == mcpguard`), `AI never`, `AI protected`,
  and always-denied domains are invariant denials. No AI tool may approve, edit
  policy, import YAML, or disable the kill switch.
- **Never raise 401.** Every HTTP auth failure must be a returned JSON response,
  not an `HTTPUnauthorized` exception, to avoid HA's IP-ban middleware. Do not add
  IP bans or IP-based MCP/token rate limits (the authorize page has its own
  per-IP limit; failed-bearer notices are rate-limited globally).
- **OAuth/MCP hygiene.** PKCE S256 only (reject `plain`), redirect URIs limited to
  the default Claude callbacks or loopback with any port, CIMD fetched only for
  allowlisted HTTPS client IDs with timeout/redirect/size limits. Tokens, codes,
  nonces and binding secrets are persisted/compared as hashes; never log secrets.
  All OAuth and MCP responses must include `Cache-Control: no-store`.
- **MCP transport.** `POST /api/mcpguard/mcp` only, stateless JSON-RPC (no
  sessions), 401 responses include `WWW-Authenticate: Bearer resource_metadata=…`,
  `server/discover` returns `-32601`. Tool outputs are structured JSON and
  attacker-controlled names/strings are sanitized before display.
- **Audit before side effects (P6).** Every tool call writes and flushes its
  pre-action audit record before execution (`flush=True`); if persistence fails,
  the tool is not run and the call is denied with `audit_unavailable`.
- **Kill switch.** `switch.mcpguard_enabled` off denies agent tool calls; it must
  never be reachable/editable by an AI tool.
- **Static tokens.** Static tokens must be bound to a profile with ask tier
  disabled; `tokens/create_static` and `connections/set_profile` reject ask-tier
  profiles for static connections. When adding control tools to `evaluate()`,
  pass `allow_ask=ctx.ask_tier` so asks remain denies for static tokens.

## Current state and gotchas

- `STATUS.md` is authoritative for milestone progress. At last update: M0 done;
  M1 backend and panel v1 done (153 tests passing; strict mypy clean), real-instance
  acceptance test outstanding. Next up: real-instance test, open storage decision,
  hypothesis/property tests, README/SECURITY/CHANGELOG/LICENSE, then M2 and M3.
- Connection requests and the CIMD cache are currently **in memory**, not in
  `.storage` as plan §16 describes; they are lost on restart. This is a known open
  decision: persist them or update the plan.
- Panel v1 covers Connections, Activity and Permissions; M4 proposal approval views
  are still to come. System-user service-call wiring, control/script/proposal/log
  tools, options-flow profile/clients/scripts/import-export, and most M2+
  shielding are not implemented yet. Sensors, diagnostics, and all six repairs are
  in place.
- The plan still lists some future files (`tests/bypass/`, `tests/e2e/`) that do
  not exist yet; the current code is a read-only M1 slice.
- `.claude/` in this repo (including nested spike copies) contains only empty
  `.cc-writes` scratch directories ignored by global git config. Project knowledge
  lives in this `AGENTS.md`; do not add project knowledge under `.claude/`.

## Git and attribution rules

Never add `Co-Authored-By`, "Generated with Claude Code", `Claude-Session`, or any
other AI attribution to commit messages or pull request descriptions.
