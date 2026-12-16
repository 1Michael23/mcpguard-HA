# AGENTS.md

Project knowledge for coding agents working on `mcpguard-ha`.

## What this is

A Home Assistant custom integration (`custom_components/mcpguard`) that acts as the
only door between AI agents and Home Assistant: a permission and approval gateway
with OAuth 2.1 + PKCE + CIMD, phone approvals, a default-deny label policy, an MCP
Streamable HTTP endpoint, an audit log, and a kill switch.

## Sources of truth

- `mcpguard-ha-plan.md` — the specification (Draft v2.1, 15 Dec 2026; target HA
  2026.12.2+). It defines architecture, invariants, milestones (§21) and acceptance
  criteria. Some details are aspirational; see "Current state and gotchas".
- `STATUS.md` — the single home for progress, the prioritised roadmap, the UX
  backlog (U1…) and decisions needed. Read it before starting work; update it when
  milestone state changes or you find or fix a backlog item. Do not start new
  planning files: add to `STATUS.md` (live state) or the plan (specification).
- `CONTRIBUTING.md` (setup, checks, pull requests, the release steps and Marketplace
  rules) and `SECURITY.md` (private reporting through GitHub, scope).
- `README.md` (user-facing overview) and `CHANGELOG.md` (keep `[Unreleased]`
  current when behaviour changes).
- `spike/README.md` — M0 spike assumptions and real-instance results. The spike is
  a throwaway reference; do not build M1+ features into `spike/`.

If implementation and plan disagree, decide which is right, then update the plan or
the code so they agree. Do not silently leave a new deviation undocumented.

## Common commands

Run all checks from the repo root with the Nix dev shell. The repository uses SHA-256
object IDs, which Nix's libgit2 cannot read yet, so `nix develop` fails with "unknown
object format 'sha256'". Use `nix-shell`: `shell.nix` evaluates the same `flake.nix` with
the inputs pinned in `flake.lock`, fetched as hash-checked tarballs. Do not use
`nix develop path:.`; it copies ignored files (spike tokens) into the world-readable store.

```sh
nix-shell --run 'ruff check custom_components tests tools && ruff format --check custom_components tests tools && mypy custom_components && mypy --strict custom_components/mcpguard && pytest tests -q'
```

Panel checks and rebuild (commit the rebuilt `custom_components/mcpguard/panel/mcpguard-panel.js`):

```sh
nix-shell --run 'cd frontend && npm run check && npm run build'
```

Useful variants:

```sh
nix-shell --run 'ruff check custom_components tests tools'
nix-shell --run 'ruff format --check custom_components tests tools'
nix-shell --run 'mypy custom_components'
nix-shell --run 'mypy --strict custom_components/mcpguard'
nix-shell --run 'pytest tests -q'
```

The dev shell runs Home Assistant **2026.12.2**, matching `hacs.json` and the plan's
minimum. `flake.lock` pins a nixpkgs master revision because nixos-unstable still had
2026.12.1 on 15 Dec 2026; the input URL is still `nixos-unstable`. Hypothesis is in
the dev shell; its `.hypothesis/` database is gitignored.

`ha-spike` / `spike-smoke` in `flake.nix` are for the M0 spike only. They own the
same OAuth/MCP URLs as the integration (`spike/README.md` §4.3); remove the spike
before running a real-instance test of `mcpguard`.

## Repository layout

- `custom_components/mcpguard/__init__.py` — entry setup, system user, view and
  broker wiring, housekeeping, startup repairs.
- `facts.py` — per-entity facts (labels, area, platform, device) for policy and tools.
- `entity.py` — shared "MCP Guard" service `DeviceInfo`. The switch and sensors
  preset `entity_id` so IDs stay `switch.mcpguard_enabled` etc.; do not switch back
  to `suggested_object_id`, which HA prefixes with the device name.
- `const.py`, `runtime.py`, `store.py` — constants, runtime state/rate limiters,
  hashed OAuth token/connection persistence (`mcpguard.connections`).
- `http/oauth.py` — PRM/ASM metadata, authorize page/script/status, token and
  revoke endpoints, CIMD fetching and redirect allowlisting.
- `http/mcp_view.py`, `mcp/protocol.py`, `mcp/tools.py` — MCP HTTP endpoint,
  JSON-RPC dispatch, and tool schemas/handlers: read tools (`whoami`,
  `list_entities`, `get_state`, `get_history`, `list_areas`) and `control` (M3).
- `mcp/history.py` — `get_history` data: raw states, long-term statistics or
  bucketed history, columnar rows and CSV.
- `resolve.py` — §11 normalisation, target expansion (`resolve_target`: HA's
  target helper without group expansion, then MCP Guard's own depth-3 group
  expansion) and the freezing `fingerprint`.
- `policy/` — schema/options validation, default profiles, presets, policy engine,
  target resolution, facts builder, read filtering.
- `approvals/broker.py`, `approvals/words.py` — mobile notification prompts,
  two-word codes, action/receipt handling, panel decisions, expiry.
- `audit.py` — append-only JSON-lines audit store (`.storage/mcpguard.audit`;
  a line on receipt and one on finish, last line per id wins on load, compacted
  atomically at 2× the 10,000-record ring; no HA `Store` envelope), redaction,
  JSON log lines and querying.
- `config_flow.py`, `websocket.py`, `switch.py`, `sensor.py`, `diagnostics.py` —
  setup/options UI, admin WebSocket API, kill switch and status sensors, and
  redacted diagnostics.
- `panel/__init__.py` — registers the admin `panel_custom` sidebar panel and
  serves the prebuilt bundle at `/api/mcpguard/panel/mcpguard-panel.js`.
- `frontend/` — Lit + TypeScript panel source (`src/mcpguard-panel.ts`) built by
  Vite to `custom_components/mcpguard/panel/mcpguard-panel.js`. It uses native
  Home Assistant components/theme CSS variables and loads no external network
  resources.
- `tests/` — `unit/`, `integration/` and `bypass/`. `tests/bypass/test_bypass.py`
  is the black-box §20.3 suite: add a `test_bNN_*` (written before the feature) and
  remove the case from `PENDING`; `test_every_case_is_tracked` enforces that every
  plan case has one or the other. `spike/` is excluded from the main test and lint
  commands.
- `tools/` — contributor tools, linted with the rest: `demo/` (scratch HA for UX checks and
  README screenshots) and `brand/` (logo generator).
- `websocket.py` `mcpguard/status` feeds the panel's header and alerts (connector URL,
  kill switch looked up by unique ID, open repairs).
  `mcpguard/audit/query` also returns `facets` (distinct clients/tools, capped) for the
  Activity filters. `websocket_policy.py` holds the access editor's commands:
  `policy/get` (policy, YAML, usage, impact, choices), `policy/save` (builder data or
  YAML; `validate_only` for drafts; audited, applied by the entry reload),
  `policy/entities` (per-entity tiers and reasons for a profile, draft or stored) and
  `labels/apply` (bulk AI role label). Those are admin-only; never surface hidden counts
  to agents (P5).

## Conventions

- Python >=3.13 (`ruff target-version = "py313"`, mypy `python_version = "3.14"`).
- Ruff line length 120, selected rules in `pyproject.toml`; keep imports sorted
  with Home Assistant imports in their own section.
- Use `probatio as vol` (HA's current validation library), **not** voluptuous.
- `mypy --strict custom_components/mcpguard` passes and should stay clean along
  with normal `mypy custom_components`.
- Frontend code is strict TypeScript (`npm run check`) and bundled by Vite
  (`npm run build`); no runtime dependencies beyond Lit, and no external network
  requests from the panel. `frontend/node_modules/` is ignored. npm packages are
  exact-pinned in `frontend/package.json` and `frontend/.npmrc` sets
  `ignore-scripts=true`; always install with `npm ci`. The committed bundle must
  match the source: `tools/release-check.sh` rebuilds it and fails if the file
  changes (CI's `checks` job does the same with `git diff --exit-code`).
- Build/CI hygiene: workflow actions are pinned by full commit SHA (GitHub
  requires it); adding an action needs its pattern in the repository's allowed
  actions list. `main` requires signed commits and blocks force pushes/deletion;
  `v*` tags are immutable (rulesets). Dependabot groups Actions and panel
  updates without auto-merge; Nix updates (`flake.lock`) are deliberate manual
  work when bumping HA. Dev-shell tools (`fonttools`, `skia-pathops`, Chromium,
  ImageMagick) come from the pinned nixpkgs; do not add ad hoc packages.
- Tests use `asyncio_mode=auto`; integration tests use the harness in
  `tests/conftest.py` (fake mobile-app notification capture, patched CIMD, OAuth
  connect helper, RPC/tap helpers). Lingering timers are tolerated in tests.
- Home Assistant integration conventions apply: async everywhere possible, use
  HA registries/helpers, ship translations only in `translations/en.json` (the Marketplace rejects `strings.json`),
  and declare required dependencies in `manifest.json`.

## Security and protocol invariants (do not regress)

- **Default deny.** Policy is label-based (`AI read/control/ask/never/protected`);
  MCP Guard's own entities (`platform == mcpguard`), `AI never`, and
  always-denied domains are invariant denials. The `AI protected` label exists
  today but denies nothing on its own; it becomes an invariant denial via I7
  when `run_script` lands (M5). No AI tool may approve, edit policy, import
  YAML, or disable the kill switch.
- **Control requires read.** A denied read tier also denies control (rule
  `read_denied`, plan §12.1); agents can never act on entities they cannot see.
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
  pre-action audit record before execution (`flush=True` appends the new JSON
  line and fsyncs it); if persistence fails, the tool is not run and the call is
  denied with `audit_unavailable`. Never go back to rewriting the whole file on
  flush.
- **Kill switch.** `switch.mcpguard_enabled` off denies agent tool calls; it must
  never be reachable/editable by an AI tool.
- **Access modes (plan §10.8).** `select.mcpguard_mode` (Open/Locked/Quiet) and per-connection
  unlocks are changed only by people and HA (select, scenes, automations, panel, approver tap),
  never by a tool. Open needs an admin or automation (`mode_open_admin`). The lock check sits
  after the invariant denials and never widens policy (`AI anytime` only gets past the lock).
  Every completed tool answer while locked carries the same notice whatever was asked (early
  argument/transport errors do not; plan §9.12); never make it depend on whether an entity
  exists or a prompt was sent. Static tokens never prompt.
- **Static tokens.** Static tokens must be bound to a profile with ask tier
  disabled; `tokens/create_static` and `connections/set_profile` reject ask-tier
  profiles for static connections. When adding control tools to `evaluate()`,
  pass `allow_ask=ctx.ask_tier` so asks remain denies for static tokens.

## Current state and gotchas

- `STATUS.md` is authoritative for milestone progress. At last update (16 Dec
  2026): M0 done; M1 accepted for reads on the real instance; M2 code complete
  except the live L1 check (Decision 1 settled: simplification pass done, G6
  restated to < 6,000 code lines); SECURITY.md done, LICENSE Apache-2.0, tags
  v0.1.0 and v0.1.1 cut
  (they shipped M3/M3.5 code, not the read-only M2 preview). M3 and M3.5 code
  complete and tested locally; real-instance checks outstanding. Bypass cases
  land with the feature they attack (M3–M5).
- `control` evaluates policy *before* checking domains and values, so a denied
  entity never leaks its attributes through an error. A named entity that is
  missing, disabled or hidden denies the whole call exactly like a policy denial
  (B30): never drop it silently, or `control` becomes an existence oracle.
  Expanded groups are evaluated too but never called. Services are called once per domain with
  `{"entity_id": [...], <value field>}` only, as the system user
  (`CONF_SYSTEM_USER` in entry data). Asks are refused (`needs_approval`) until
  M4 proposals exist. Tests use the `services` fixture in `tests/conftest.py`,
  which records calls instead of touching devices.
- Size budget (plan G6, restated 16 Dec 2026 to < 6,000 non-blank, non-comment
  lines): the integration is about 6,779 raw lines / 5,622 code lines after the
  2026-12-16 simplification pass, leaving ~378 lines of headroom. Prefer
  simplifying over adding; see `STATUS.md`.
- Successful tool calls must finish their audit record with a `decision`; the panel
  filter and sensors rely on it.
- Free-text tool arguments use `resolve.reject_templates`; entity IDs must be ASCII
  before lower-casing (B9, §11.2). Apply both to every new tool argument.
- `access.py` holds mode/unlock logic; `select.py` the mode entity (fixed ID
  `select.mcpguard_mode`, like the switch). Unlocks live in memory (`Runtime.unlocked`), so a
  restart or plain reload re-locks; only `policy/save` carries them over (`access.stash_unlocks`
  before the reload, `restore_unlocks` after the platforms set up, 30 s TTL). New installs start Locked, but the `guard` test fixture sets Open;
  tests of locking set the mode explicitly. Own entities call `entity.protect_own_entity`
  (AI never label, not exposed to voice assistants).
- The panel renders `ha-menu-button` when `narrow`; keep it, as HA hides the
  sidebar on phones.
- UX checks and README screenshots use the demo instance in `tools/demo/` (see its README):
  a scratch HA with `demo:`, a fake Companion phone whose push URL is a local capture server, the
  real config flow over REST, and screenshots via headless Chromium CDP. It patches a *copy* of the
  integration for neutral agent names; never patch the real integration for this. Start its HA
  from the dev shell: nixpkgs' bare `hass` lacks the frontend, and the panel then answers 404.
- The logo (`brand/*.png` and `mcpguard:logo` in `panel/icons.js`) comes from
  `tools/brand/make_logo.py`; regenerate rather than edit by hand. `icons.js` is registered with
  `frontend.add_extra_js_url` so the sidebar and entities can use the icon on every page;
  `hass.data[frontend.DATA_EXTRA_MODULE_URL]` is a `UrlManager` (check `.urls` in tests).
- Approval notifications carry `url` (iOS) and `clickAction` (Android): a plain tap opens the
  panel, while the action buttons appear only on a long-press. Keep the tap target, or a tap
  leaves the request unanswerable from the phone.
- Never type invisible characters (zero-width, bidi controls) into files; write escapes through a
  script. `tests/unit/test_source_hygiene.py` fails on them.
- Connection requests and the CIMD cache stay in memory by design (owner
  decision 2026-12-16; plan §16 updated to match). A policy save's entry reload
  clears them; the panel warns before saving.
- The panel has Connections, Activity, Profiles, Entities and Config. The last three are
  one `mcpguard-access` element (`frontend/src/access.ts`) so a draft survives tab
  changes; shared helpers live in `frontend/src/shared.ts`. Cells rendered inside
  `ha-data-table` cannot use the element's classes (separate shadow root); use inline
  styles there, and columns other than `main` need `showNarrow: true` to appear on phones. Keep the
  panel minimal: no decorative card subtitles (informative state lines such as "unsaved changes"
  are fine), colour only for what needs attention, filters behind a
  Filters button, and no product-specific branding (default profile keys `claude_*` display as
  Chat/Developer via `shared.ts`). M4 proposal approval views
  are still to come. Script/proposal/log tools, options-flow profile/clients/scripts/import-export, and most M2+
  shielding are not implemented yet. Sensors, diagnostics, and all six repairs are
  in place.
- The plan still lists some future files (`tests/e2e/`) that do
  not exist yet.
- `.claude/` in this repo (including nested spike copies) contains only empty
  `.cc-writes` scratch directories ignored by global git config. Project knowledge
  lives in this `AGENTS.md`; do not add project knowledge under `.claude/`.

## Git and attribution rules

The GitHub repository (`1Michael23/mcpguard-HA`) uses SHA-256 object IDs (GitHub
preview), and every commit is GPG-signed. Pushes there do not start GitHub Actions yet;
run the `Validate` workflow with `gh workflow run Validate` before a release (steps in
`CONTRIBUTING.md`). Marketplace installs must use release tags: it cannot download a 64-character
commit ID.

Never add `Co-Authored-By`, "Generated with Claude Code", `Claude-Session`, or any
other AI attribution to commit messages or pull request descriptions.
