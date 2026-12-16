# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses semantic versioning.

## [Unreleased]

### Added

- `SECURITY.md` (private reporting through GitHub) and `CONTRIBUTING.md` (setup, checks, release
  steps).
- `tools/demo/`: a scratch Home Assistant with a realistic house, for UX checks and the README
  screenshots. `tools/brand/make_logo.py` regenerates the logo.
- A test that fails on invisible formatting characters in the source.
- A test keeping the release version declarations and the minimum Home Assistant version in sync,
  and a Home Assistant update checklist in `CONTRIBUTING.md`.
- A `mcpguard_decision` event on the HA event bus for every tool-call decision (record id,
  connection, client, profile, tool, decision, rule, outcome, entities — never secrets), for
  user automations.
- Unit tests for `entity.py` (shared device info, fixed entity IDs, `protect_own_entity`) and
  `facts.py` (labels, area, platform, device facts, `usable()`, child-device parent walks).
- `tools/release-check.sh`: runs every check, rebuilds the panel and fails if the committed
  bundle changed, and with a tag argument verifies its GPG signature.
- CI `checks` job (ruff, mypy, pytest, `npm ci --ignore-scripts`, panel typecheck/build and a
  committed-bundle diff) beside hassfest and the HACS check; Dependabot config for Actions and
  the panel dev dependencies (grouped, no auto-merge).

### Changed

- The audit store now writes append-only JSON lines to `.storage/mcpguard.audit` instead of
  rewriting the whole ring buffer on every flush. Pre-action flushes append only the new line;
  a record's later outcome appends one more line for the same id, and the last line per id wins
  when loading. The file is compacted atomically at 20,000 lines. The old Store envelope is not
  read (pre-1.0 format change).
- Simplification pass with no behaviour change across the Python modules (about 420 lines
  removed): a shared WebSocket command decorator, tool schema builders, one external URL
  validator, deduplicated OAuth response helpers, audit/store load helpers and simpler
  policy/facts/target-resolution code.
- Supply-chain hardening: npm dependencies are exact-pinned and installs skip lifecycle scripts
  (`frontend/.npmrc`); `fonttools`, `skia-pathops`, Chromium and ImageMagick come from the
  pinned dev shell instead of ad hoc packages; release notes include the tag commit ID and the
  source archive SHA-256.
- GitHub settings: `main` requires signed commits and blocks force pushes and deletion; `v*`
  tags are immutable; Actions are SHA-pinned and restricted to an allowlist (GitHub-owned,
  verified, home-assistant, hacs/action, cachix/install-nix-action); wiki and projects are off.

### Fixed

- The M0 spike's sanitising regex held literal zero-width and bidi characters; they are escapes
  now.
- Bucketed `get_history` output is now time-weighted by how long each value was held, and
  unchanged buckets carry the last value forward instead of being dropped.
- `get_history` CSV output escapes cells that begin like spreadsheet formulas.
- Dead code removed (duplicate `@callback`, a trivial wrapper, hard-coded label roles in the
  options flow, a dead sensor bus subscription) and dead panel CSS, with the bundle rebuilt.
- Documentation reconciled with the shipped 0.1.x tags: AGENTS.md, STATUS.md, the plan
  (§16 persistence, §21 milestones, §17.1, §19), README and this changelog.

## [0.1.1] — 2026-12-16

### Fixed

- Tapping an approval notification (instead of long-pressing it) now opens the MCP Guard
  Connections page, where the request can still be answered. Before, it opened the default
  dashboard and the request was left with no buttons (iOS `url`, Android `clickAction`).
- The MCP Guard logo is used everywhere: sidebar, panel header and kill switch, through a small
  `mcpguard:` icon set. The `AI never` label gets its own icon for new installs.
- The panel keeps one width on every tab instead of jumping wider on Profiles, Entities and Config.

## [0.1.0] — 2026-12-16 (Preview: connect, read, control, access modes)

### Added (publishing)

- Apache-2.0 licence.
- GitHub Actions validation with hassfest and the HACS check.
- Brand icon (`brand/icon.png`, `icon@2x.png`): a shield with a hub, from Material Design Icons.
- Manifest `categories` (`security_safety`, `ai_voice`) and a UI-only `CONFIG_SCHEMA`.
- Translations ship only as `translations/en.json`; `strings.json` is gone, as the Marketplace requires.
- `shell.nix` for the dev shell, because Nix cannot read the SHA-256 repository through `nix develop` yet.

### Changed (panel cleanup)

- Header: the mode is a compact Quiet / Locked / Open switch beside an On/Off toggle for agent
  access; the subtitle and help line are gone (mode help is a tooltip).
- Connections: one line per connection (kind, profile, last used), one Unlock/Lock button, and
  profile, details and Revoke behind a ⋯ toggle. The connect card shows only when there are no
  connections or **Connect** is pressed, and gives a plain "remote MCP server" instruction.
- Activity: one compact line per record that expands for details; only denials and lock blocks
  are coloured; filters open from a **Filters** button and show as removable chips.
- Entities: one Access column (Switch, Ask to switch, See only, Hidden), labels as icons, the
  same Filters button and chips, and a plain count line. The Why column now explains visibility
  for see-only entities instead of the missing control label.
- Profiles: only tools that exist are listed; Delete appears only when a profile can be deleted.
- Default profiles display as **Chat**, **Developer** and **Read only** (stored keys unchanged).
- Explanatory card subtitles removed.
- Activity groups records under Today, Yesterday and earlier days with minute times, names the
  entities involved, and says who changed the mode (a person or quiet hours) and where a
  connection was unlocked from. A profile's header lists the connections that use it.
- Unlock and lock audit records carry the connection's name, so they filter and export by client.

### Fixed (panel)

- An unclosed `@media` block meant hint, dialog and token-box styles applied only on narrow
  screens.

### Added (access modes)

- `select.mcpguard_mode`: **Open**, **Locked** (default for new installs) or **Quiet**. It works
  in scenes and automations; choosing Open needs an admin or an automation.
- While locked, a connection reaches only entities labelled the new **AI anytime** label (created
  automatically). A blocked call sends one phone prompt, "Unlock 2h / Not now", for that
  connection, with a 30-minute cooldown; static tokens never prompt. Unlock length is set by
  `approvals.unlock_hours` (1–24).
- Quiet mode sends no prompts and refuses new connections. Quiet hours now switch the mode to
  Quiet and back to Locked instead of being checked on each call.
- `whoami` reports `access` (`mode`, `locked`, `unlocked_until`) in place of `quiet_hours_now`.
- Panel: mode strip, Locked/Unlocked chips with Unlock, Lock and Lock all, an Anytime column,
  filter and bulk action, "Allow anytime" on blocked Activity records, and "Unlock for (hours)".
- Admin WebSocket commands `connections/unlock` and `connections/lock`; `labels/apply` takes
  `anytime`.
- Saving the policy keeps unlocked connections unlocked until their original end time (a restart
  still re-locks). The save bar lists them with **Lock all**.

### Fixed (review)

- MCP Guard's own entities (kill switch, mode, sensors) are no longer exposed to Assist, Alexa
  or Google Assistant.
- Opening Profiles, Entities or Config directly by URL (or refreshing there) no longer leaves the
  editor loading forever.

### Added (places and analysis)

- Rules by integration as well as area and floor.

### Changed (panel overhaul)

- Permissions is replaced by three tabs built for large installs:
  - **Profiles**: a graphical builder (parent, approval prompts, tools, read and control rules
    by label, area, floor, integration, domain or entity, with a searchable multi-select picker;
    limits and quiet hours). Changes are a draft with live counts and a Save/Discard bar.
  - **Entities**: every entity for a profile in a virtualised table with what it allows and why,
    filters by access, area, floor, integration, domain and AI label, and bulk AI labelling.
  - **Config**: the whole policy as YAML, with Check (line/column errors and impact), Save,
    Copy and Download.
- New admin WebSocket commands `policy/get`, `policy/save`, `policy/entities` and
  `labels/apply`; `policy/preview` and `policy/set_rules` are removed.
- Activity filters by area, floor and integration; `list_entities` filters by floor and integration.
- `get_history` for analysis: up to 10 entities, spans up to years using long-term statistics,
  hourly/daily/weekly/monthly mean, min and max, compact columnar rows or CSV, and paging.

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

- `control` no longer reveals whether a hidden entity exists: naming an allowed entity together with
  a missing, disabled or hidden one now denies the whole call with the same answer as a policy
  denial (bypass case B30). Before, a missing entity was silently dropped and the rest ran.
- A `control` call whose service fails with an unexpected error now records which domains already
  ran (`service_error`, with `entities`) and remembers the idempotency key, so a retry cannot run
  them twice; a call that times out and fails later is logged instead of lost.
- `get_history` bounds every database read by `max_points` (row limits and clamped ranges, then
  `next_start`), so a long explicit range or a busy sensor no longer loads every row into memory.
- The Profiles, Entities and Config editor is hidden while Connections or Activity is open; its
  `:host { display: block }` style had overridden the `hidden` attribute.
- Unsaved YAML edits are no longer silently replaced by a builder save, and copying a profile no
  longer keeps its `inherit` link (Copies are independent).
- `get_history` keeps sub-second timestamps for raw states, so paging cannot duplicate or reorder
  changes within the same second, and adds a `warning` when the requested range is not covered by
  the available history or statistics.
- Control now requires read: a denied read also denies control (rule `read_denied`), so an agent
  can never act on an entity it cannot see, and the Entities table no longer shows "Hidden / Allow".
- Bucketed history with mixed numeric and string states degrades to states instead of presenting
  a mean as a state; raw buckets are aligned to the requested start (documented).
- Policy YAML caps aliases (32) against alias bombs, `policy/get` reports profile `usage` as
  structured `{kind, name}` entries, and `labels/apply` caps each entity ID at 255 characters.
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
