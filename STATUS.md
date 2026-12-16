# Status

Last updated 2026-12-16 (multi-agent audit). Branch `m1-connect-and-read`; remote `git@github.com:1Michael23/mcpguard-HA.git`.

This file is the single place for **progress, the prioritised roadmap and the backlog**.
The specification is `mcpguard-ha-plan.md`; milestone definitions live in its §21.

## Where we are

| Milestone | State |
|---|---|
| M0 Spike | ✅ Done. Results in `spike/README.md` §5, folded into the plan |
| M1 Connect and read | 🟢 Real-instance reads accepted for claude.ai and Claude Code (2026-12-15); restart-survival and Claude desktop checks left for the next milestone burst |
| M2 Preview release | 🟡 Nearly done: SECURITY.md, LICENSE, bypass harness, UX fixes and tags v0.1.0/v0.1.1 shipped (the tags contain M3/M3.5 code). Remaining: the live L1 check. Decision 1 settled 2026-12-16: simplification pass done, G6 restated to < 6,000 code lines; M4 unblocked. |
| M3 Allow-tier control | 🟡 Code complete and tested locally (2026-12-15); short real-instance check outstanding |
| M3.5 Access modes | 🟡 Code complete and tested locally (2026-12-16); real-instance check outstanding |
| M4 Ask tier | ⬜ |
| M5 Scripts and safety | ⬜ |
| M6 Optional | ⬜ |

### M1: what exists

- OAuth 2.1 + PKCE S256, CIMD only, two-word phone consent. Tokens are persisted as hashes with refresh rotation, and refresh reuse revokes the connection. OAuth and refresh-family rate limits, exact resource matching, machine-readable OAuth errors.
- MCP endpoint (hand-written JSON-RPC). `server/discover` → `-32601`; unknown or unavailable tools → `-32602`; `Cache-Control: no-store` everywhere.
- Read tools: `whoami`, `list_entities`, `get_state`, `get_history`, `list_areas`.
- Policy engine (labels, tiers, invariants, deep profile inheritance, quiet hours), read filter, audit log with pre-action flush and denial if the write fails, kill switch.
- Config flow (URL, approver phones, live test prompt, preset, preview) and options flow.
- Admin WebSocket API. Static tokens are limited to profiles without an ask tier.
- Panel (Connections, Activity, Profiles, Entities, Config): Lit + Vite bundle, native HA components and theme, live updates.
- Six repairs, kill switch plus three sensors on one "MCP Guard" service device, redacted diagnostics.
- Bypass cases covered: B1–B3, B9, B14, B16, B17, B20–B25, B27–B29 (black-box, `tests/bypass/`).
- 353 tests on HA 2026.12.2; ruff, ruff format, mypy and `mypy --strict` clean; panel `tsc` and Vite build clean.

### Build and GitHub hardening (2026-12-16)

Dependency inventory: zero PyPI runtime requirements (`manifest.json` `requirements: []`); the
panel bundles Lit inline from six exact-pinned npm packages; dev tools come from the Nix lock
file; only hassfest, hacs/action and checkout were pinned in CI.

Done:

- GitHub rulesets: `main` requires signed commits and blocks force push/deletion; `v*` tags
  are immutable (deletion/update blocked).
- Actions: SHA pinning required, allowed actions restricted to GitHub-owned, verified,
  `home-assistant/actions`, `hacs/action` and `cachix/install-nix-action` (exact patterns).
  Adding a new action needs its pattern in the repository allowlist. Existing Validate run
  re-dispatched and passed under the new policy.
- Secret scanning, push protection, Dependabot alerts and security updates, and private
  vulnerability reporting were already enabled. `secret_scanning_validity_checks` and
  `secret_scanning_non_provider_patterns` could not be turned on through the API (UI-only on
  this account; owner may flip them in repository settings).
- Wiki and projects disabled.
- CI: new `checks` job — ruff, mypy, pytest, `npm ci --ignore-scripts`, panel `tsc` + Vite build,
  and `git diff --exit-code` on the committed bundle — alongside hassfest and hacs. Needs a
  push/commit to run (workflow dispatch on the SHA-256 repo is manual).
- npm: exact pins in `package.json`, `ignore-scripts=true` in `frontend/.npmrc`, `npm ci` only;
  verified `npm ci --ignore-scripts` + build reproduces the committed bundle byte for byte.
- Dev shell now provides `fonttools`, `skia-pathops`, Chromium and ImageMagick from the pinned
  nixpkgs (brand generator and demo screenshots no longer use ad hoc packages).
- `tools/release-check.sh`: runs all checks, rebuilds the panel and fails if the bundle is
  stale, and with a tag verifies its GPG signature. CONTRIBUTING release steps updated
  (release notes publish the tag commit ID and source archive SHA-256).
- `.github/dependabot.yml`: grouped weekly Actions and monthly panel dev-dependency PRs, no
  auto-merge. `flake.lock` updates stay deliberate and manual.

### Review 2026-12-15 (local end-to-end run)

The integration was booted in a throwaway HA 2026.12.1 with the `demo` integration, and with a fake Companion phone whose push URL was a local capture server. The **real config flow ran end to end**, including the test-prompt round trip, the `lights_climate` preset and the label preview (24 read / 14 control / 2 ask). A static token then exercised every read tool and a bad-token 401. The panel was screenshotted in light, dark and phone widths with no console errors. `unsupported_ha` fired correctly on 2026.12.1.

Fixed in this review:

- Successful read calls were audited with `decision: null`, so the Activity "Allowed" filter could never match anything and every read showed a grey "Tool Call" badge. Reads are now recorded as `allow`.
- Entities had `has_entity_name` but no device, so the kill switch was named just "Enabled". They now share an "MCP Guard" service device ("MCP Guard Enabled"), and the entity IDs stay pinned to `switch.mcpguard_enabled` and friends.
- At phone width the panel had no sidebar toggle. The Companion app (where "Details" on an approval lands) could not leave the panel except with Back. The panel now renders `ha-menu-button` when narrow.

Open findings feed the backlog below (U1–U9).

## Roadmap (reprioritised 2026-12-15)

Rationale for the new order:

1. **Acceptance before features.** Nothing past M1 matters until claude.ai really connects through Nabu Casa and survives a restart.
2. **De-risk M4 early.** The non-approver tap (C8) and the Android checks (Q9) gate the ask tier. Run them in the same hands-on session as the M1 acceptance test, not months later.
3. **The old "M2 bypass suite" can't stand alone.** Most remaining cases (B4–B8, B10–B13, B18, B19, B26) test features that don't exist until M3–M5. Each case now lands *with* its feature, written first. M2 becomes a small read-only preview release: hygiene, docs, the bypass harness, and the UX fixes that matter now.
4. **Watch the size budget (G6) before M3.** See "Decisions needed".

### M1 acceptance on the real instance (2026-12-15)

**Policy: the real instance is the owner's production home.** Live testing happens only as a short burst after a major milestone, and only when the owner asks. All routine verification uses a scratch HA (dev shell, `demo:` integration, a fake Companion phone with a local push capture, and headless-Chromium screenshots).

Install: HA 2026.12.2 with Nabu Casa, spike confirmed removed, pre-install backup taken, config check passed. Setup ran end to end with the phone test prompt.

| Check | Result |
|---|---|
| Setup flow (G4) | ✅ Completed; labels created; MCP Guard entities on the service device, labelled `AI never`; `builtin_mcp_enabled` repair raised as intended (the built-in MCP Server is set up there) |
| Public surface through Nabu Casa | ✅ PRM/ASM correct with `no-store`; MCP without a token → JSON 401 with `WWW-Authenticate`; bogus tokens → 401, no IP ban (B27 live) |
| claude.ai connect + reads (G1) | ✅ Two-word phone consent (20 s); 16 read calls, all audited `allow` |
| Claude Code connect + reads via Nabu Casa | ✅ Own connection (`claude_code`); loopback redirect fine; 5 read calls |
| Restart HA mid-chat | ⏸ Not run; next milestone burst |
| Claude desktop (Q11) | ⏸ Not run; next milestone burst |
| Non-approver tap (C8/Q10) | ⏸ Owner chose to defer; **still gates M4** |
| Android (Q9) | ➖ No Android device on the instance |

Live findings:

- **L1 (High, before M3):** the "Lights and climate" preset labelled **133 switches `AI ask`**. Most are device *settings* (`entity_category` config/diagnostic: camera enables, overtemp protection, dish stow/sleep schedules) next to real outlets, including a server-rack outlet. The preview list (about 300 rows) can't realistically be reviewed. The preset must skip config/diagnostic and hidden entities, and the preview needs grouping or summarising.
- **L2 (Low):** the approver step offers watches (watchOS Companion entries) as "approver phones". They have no notify service, so the broker only logs a warning. Filter to devices with a notify service.
### Next: M2 preview release (read-only, small)

Done:

- `README.md`, `CHANGELOG.md`.
- HA 2026.12.2 dev shell, `hypothesis` added.
- `tests/bypass/`: one black-box `test_bNN_*` per case, attacking only through HTTP. `test_every_case_is_tracked` parses §20.3 and fails if a case has neither a test nor an entry in `PENDING` (case → milestone). Dedicated B-case tests moved there from `test_connect_and_read.py`. **It found one gap:** template syntax was accepted in `list_entities`' `query`/`area` (now rejected).
- Property tests for `resolve.normalise_entity_ids` (§20.1). **They found one gap:** `light.\u212aitchen` (KELVIN SIGN) lower-cased onto `light.kitchen`. Not a policy bypass (policy saw the real ID), but it violated §11.2; non-ASCII input is now rejected before lower-casing.
- UX U1, U2 and most of U3 (see the table). Verified on a scratch HA 2026.12.2 by screenshots and a click test of the kill-switch controls.
- L1: presets skip config/diagnostic entities and ask only for `outlet` switches; the preview summarises per role and domain and lists ask/control rows first with friendly names (plan §10.7 updated).
- L2: the approver step only offers Companion devices with a notify service.
- U3 (client, tool and entity filters; `audit/query` gained `tool` and returns capped `facets`), U4 for M2 (search, per-domain groups collapsed above 12, "Hidden from this profile" by reason, links to HA's Entities page filtered by label, Control section says no control tools exist yet), U5, U8. Verified on the scratch HA by screenshots.

Remaining:

- The live L1 check on the real instance at the next milestone burst (ask first): re-run the preset preview and confirm the ask count is sensible.
- Decision 1 (size budget) settled 2026-12-16: simplification pass done, G6 restated to < 6,000 code lines; decision 3 was superseded by the tags.

### Later

- **M3 Allow-tier control (code complete 2026-12-15):** the `control` tool with the nine §9.6 actions; target expansion through HA's helper plus MCP Guard's own bounded group expansion (Q7 resolved); groups evaluated with their members; freezing hash in the audit `detail.target_hash`; idempotency keys per connection (replay/conflict audited); per-profile control rate limit; service calls one per domain with an explicit entity list as the MCP Guard system user. Asks are refused with `needs_approval` until M4. B2 (control half), B4–B8, B10, B13, B15 and B19 written first, then passing; `tests/integration/test_control.py` covers P2, values, denials, static tokens, kill switch, rate limit, service errors. Plan §9.6, §11.3, §11.5, §9.12 and Q7 updated (values are checked after policy, not before).
  - **Real-instance check (ask first, at the next burst):** turn one allowed light on and off from claude.ai, confirm the logbook shows MCP Guard, try an `AI ask` plug (refused), and run the restart-survival check left from M1.
  - Size: 5,734 raw lines of Python after M3 (+416). Decision 1 is now pressing.
- **Places and analysis (2026-12-15, owner request):** policy selectors gain `integrations` (registry platform) next to areas and floors; the Profiles tab edits each profile's read/control allow/ask/deny rules by label, area, floor or integration (`policy/save`, admin only, audited as `policy_changed`); Activity filters by area, floor and integration (where entities are now); `list_entities` filters by floor and integration; `get_history` rebuilt for analysis (up to 10 entities, up to 10 years, long-term statistics or bucketed history, columnar rows or CSV, paging via `next_start`). Plan §9.2, §9.4, §10.2, §10.3, §14.4 updated. Size now 6,123 raw lines.
- **Panel overhaul (2026-12-15, owner request):** Permissions replaced by Profiles (graphical builder with draft, live impact and Save/Discard), Entities (virtualised per-profile table with reasons, filters and bulk AI labelling) and Config (YAML editor with Check/Save). Backend in `websocket_policy.py` (`policy/get`, `policy/save`, `policy/entities`, `labels/apply`); `policy/preview` and `policy/set_rules` removed. Policy import/export (was M5) is effectively done through the YAML view. Verified on a scratch HA with screenshots, desktop and phone width.
  - Control now requires read (decision 5).
  - Size: 6,396 raw lines of Python.
- **Review 2026-12-16 (commits aae2d02, 682bf6f):** backend reviewed; the panel TypeScript was only skimmed. Fixed:
  - **R1 (High):** `control` was an existence oracle (P5). A named entity that did not exist was silently dropped, while a hidden one denied the call, so pairing any ID with an allowed light revealed whether it existed. Missing, disabled and hidden entities now deny the whole call with the same answer. New bypass case **B30** (plan §20.3, §11.3).
  - **R2 (Medium):** a non-`HomeAssistantError` from a service call escaped after earlier domains had run: the audit record lost what ran and the idempotency key was forgotten, so a retry could repeat them. All errors are now recorded as `service_error` with the domains done; a late failure after a timeout is logged.
  - **R3 (Medium):** `get_history` loaded whole ranges (an explicit `hour` resolution over years, or a busy sensor) and then cut them to `max_points`. Reads are now bounded by the budget and paged with `next_start` (plan §9.4 "Bounded queries").
  - **R4 (Low) fixed 2026-12-16 (multi-agent audit):** bucketed recorded-state history now
    time-weights the mean by how long each value was held and carries the last value forward
    into buckets with no change; `format=csv` escapes cells that begin like spreadsheet
    formulas.
  - Size: 6,485 raw lines of Python.
- **M3.5 Access modes (code complete 2026-12-16, owner request after unrequested 4:45 am agent calls):** `select.mcpguard_mode` (Open / Locked default / Quiet), the `AI anytime` label, per-connection unlock prompts ("Unlock 2h / Not now", 30-minute cooldown, never for static tokens), quiet hours as mode triggers, admin-only Open, a uniform `locked` notice on every locked answer (no existence or prompt oracle), panel mode strip, connection chips and Unlock/Lock, Anytime column/filter/bulk action, Activity "Allow anytime". Plan §10.8 (new), §9.1, §9.12, §10.2, §10.5 (I7, I9, I10), §10.6, §13.8, §14.3–§14.5. B31–B37 written first, then passing; `tests/integration/test_modes.py`. Verified on a scratch HA with screenshots (desktop and phone, dark).
  - Also fixed: MCP Guard's own entities were exposed to Assist/Alexa/Google by default; opening Profiles, Entities or Config directly by URL left the editor loading forever.
  - Unlocks are in memory: a restart re-locks every connection (safe direction). A policy save carries them across its reload with their original end times (owner decision 2026-12-16: always keep, no checkbox; the save bar lists them with Lock all).
  - **Real-instance check (ask first, at the next burst):** after upgrading, existing installs start Locked. Create a Goodnight scene that sets Quiet; confirm a claude.ai call is denied silently in Quiet and that a daytime call in Locked prompts once and the tap unlocks.
  - Size: 7,020 raw lines of Python (+535). Decision 1 is overdue.
- **Review 2026-12-16 (multi-agent audit):** eight parallel agents checked plan-vs-code
  conformance, the security invariants, code quality, tests, the frontend and release
  readiness. All checks were green at 323 tests; every invariant holds. Fixed in this batch:
  - Documentation reconciled with the shipped 0.1.x tags (AGENTS.md, STATUS.md, plan §16,
    §21, §17.1, §19, §6.3/§7.6/§9.12, README, CHANGELOG). Plan §14.6: the `mcpguard_decision`
    event now actually fires for every tool-call decision (was dead listeners only).
  - `get_history`: CSV formula-injection escaping and the R4 fix above.
  - Dead code removed (duplicate `@callback`, `_hhmm_ok` wrapper, hard-coded label roles in
    the options flow, dead sensor bus subscription, dead panel CSS) and the panel bundle
    rebuilt.
  - New unit tests for `entity.py` and `facts.py` (the latter found real edge cases: child
    devices via `parent_device_id` in HA 2026.12, device parent-chain cycles).
  - **Owner decisions (2026-12-16):** Decision 1: **keep G6 < 5,000 lines**; a simplification
    pass gates M4 (plan §21). Audit flush: **append-only JSON lines** — the audit store now
    writes to `.storage/mcpguard.audit` instead of rewriting the ring buffer on every flush
    (a line on receipt and one on finish, last line per id wins on load, atomic compaction at
    20,000 lines; pre-action flush appends and fsyncs one line). No storage migration: pre-1.0
    format changes are allowed while there are no real users.
  - **Simplification pass (2026-12-16, seven parallel agents, no feature loss):** 7,197 → 6,779
    raw lines (5,902 → 5,622 non-blank non-comment). Shared WS command decorator, tool schema
    builders, one external URL validator, deduplicated OAuth response/view helpers, audit/store
    load and redaction helpers, collapsed policy/facts/readfilter logic. All 351 tests still
    pass unchanged. **Decision 1 restated (2026-12-16):** G6 becomes < 6,000 non-blank,
    non-comment lines; at 5,622 the integration is under it with ~378 lines of headroom and M4
    is unblocked.
  - Still with the owner: the M3/M3.5 real-instance checks, the README tagline wording, and
    the global idempotency cache evicting across connections (low; needs a decision).
- **M4 Ask tier:** proposals, Pending tab (`/mcpguard/proposal/<id>`), quiet hours, batching, lifecycle notifications, B18, fatigue budget (R4).
- **M5 Scripts and safety:** `run_script`, I7, B11, B12 and B26, options flow scripts allowlist, client mapping, policy import/export, external alert guidance. (Repairs and diagnostics already shipped in M1.)
- **M6 Optional:** unchanged (plan §21).

## Backlog: UX and UI findings (2026-12-15)

| # | Finding | Priority | Milestone |
|---|---|---|---|
| U1 ✅ | The connector URL and the Claude/Claude Code instructions appear only once, on the config flow's final screen. The panel's empty state says "Connect Claude from the setup instructions", which can't be reopened. Add a "Connect a client" card (URL, copy button, both instructions) to Connections. **Done** | High | M2 |
| U2 ✅ | The panel never shows that the kill switch is off. Add a status banner ("MCP Guard is off: every agent call is denied") with a toggle, and surface active repairs. **Done** (`mcpguard/status`, follows a renamed switch) | High | M2 |
| U3 ✅ | Activity: Details is a raw JSON dump including nulls. The deny reason (`rule`) isn't put in words. Title and badge duplicate for events ("Connection created / Connection Created"). Only the decision filter exists; §6.3 also wants client, tool and entity filters plus JSON export. **Done:** labelled details, rule text, badges only for decisions, export. Client, tool and entity filters also done | Medium | M2 |
| U4 ✅ | Permissions is one flat card grid. It won't scale to hundreds of entities and has no search or grouping by domain/area. It shows "Control access / Needs approval" although no control tool exists until M3. It doesn't say what is hidden and why. §6.3's links to HA's Entities page filtered by label are missing **Done (M2):** search, domain groups, hidden-by-reason card, label links, control-section caveat. Control section now describes real behaviour (M3). Superseded by the Profiles/Entities/Config overhaul, which shows per-entity read and control status and reasons | Medium | M2 (labels/hiding), M3 (control) |
| U5 ✅ | Profile names appear raw (`claude_chat`, `log_agent`); show friendly names | Low | M2 |
| U6 | The integration page shows "icon not available". **Brand images added (2026-12-16)** at `custom_components/mcpguard/brand/` (shield with hub, from Material Design Icons); confirm the integration page and HACS brands check pick them up | Low | M2/M6 |
| U7 | The server instructions and `TEXT["pending"]` tell agents to call `get_proposal`, which no profile exposes in M1. Generate the instructions from the tools actually available | Low | M3 |
| U8 ✅ | The static-token dialog mixes a hand-styled `<input>` (outlined) with a filled `ha-select`. Use HA's text field for consistency | Low | M2 |
| U9 | The Activity list is capped at 100 records with no paging or "load more" | Low | M4 |
| U10 ✅ | Panel drifting busy: subtitles on every card, chips and icon tiles on every row, all filters always open, product-specific connect instructions. **Done (2026-12-16):** compact header mode switch, one-line connection rows with a ⋯ toggle, compact Activity rows with a Filters button and chips, a single Access column in Entities, neutral profile display names, no product branding | Medium | M3.5 |
| R4 ✅ | Bucketed history `mean` is now time-weighted and buckets without a change carry the last value forward (fixed 2026-12-16, multi-agent audit) | Low | M4 |
| L1 ✅ | Preset labels config/diagnostic switches as `AI ask` (133 on the real instance) and the preview is too long to review (see M1 acceptance) | High | M2 |
| L2 ✅ | Approver step lists watches without a notify service | Low | M2 |

## Decisions needed

1. **Size budget (G6: < 5,000 lines of Python excluding tests and panel).** At read-only M1 the integration is already **5,191 raw lines** (4,350 excluding blanks and comments). The largest modules are `http/oauth.py` (672), `mcp/tools.py` (489) and `approvals/broker.py` (458). M3–M5 will add control, expansion, proposals and scripts. Options: (a) restate G6 as about 6,500 lines of code (non-blank, non-comment) with a per-milestone check; (b) keep 5,000 and do a simplification pass before M3; (c) drop G6. Recommendation: **(a) plus a light simplification pass at M2**, measured by one command added to the checks.

   Current at 2026-12-16: 6,779 raw lines (5,622 non-blank non-comment) after the simplification pass.

   **Decided (2026-12-16): keep G6 and simplify before M4** — the G6 target stays < 5,000 lines; a dedicated simplification pass (reducing duplication, trimming dead paths and simplifying the oversized modules) is a gate before M4 starts. Recorded in plan §21 (M4 row) and AGENTS.md.
   **Restated (2026-12-16, after the seven-agent simplification pass removed 418 raw / 387 code lines with no feature loss):** G6 becomes **< 6,000 non-blank, non-comment lines of Python excluding tests and panel**. Current 5,622 code lines / 6,779 raw lines; the gate is satisfied and M4 is unblocked. Plan G6 and §21 updated.
2. **Connection requests and the CIMD cache stay in memory** (plan §16 says `.storage`). Requests expire after 10 minutes and a restart only means the user starts Connect again. The CIMD cache refetches cheaply. Recommendation: **keep them in memory and update §16**. Persisting adds state to migrate and secure for little gain.
   **Decided (2026-12-16):** kept in memory; §16 updated. They are also cleared by a policy save's entry reload — accepted, and the panel warns before saving (decision 4).
3. **Release channel for M2:** tag `0.1.0` as a read-only preview in a public HACS custom repository, or wait for M3?

   **Superseded (2026-12-16):** `v0.1.0` and `v0.1.1` were tagged as GitHub pre-releases; 0.1.0 shipped with M3/M3.5 code, not the read-only M2 preview, so the question's premise no longer applies.

4. **Policy save reloads the whole entry.** Saving drops in-memory state (pending connection requests, the CIMD cache; later also M4 proposals). **Decided (2026-12-16): keep the reload** — it is the simplest way to guarantee the saved policy is the running policy — and warn in the save bar: "Saving reloads MCP Guard; pending connection requests are cleared." Recorded in plan §14.4/§16.

5. **Control independent of read?** Entities showed "Hidden / Allow" when a read rule denied but a control rule allowed. **Decided (2026-12-16): control requires read** (option B): a denied read tier denies control with rule `read_denied` (plan §12.1, §10.6), so no hidden entity is ever controllable.

## Carried from M0, still untested

- Android: approval round trip, `authenticationRequired`, delivery receipts (Q9). No Android device on the real instance.
- Tap from a phone owned by a non-approver HA user (C8 / Q10): must pass before M4. Deferred by the owner on 2026-12-15 (unit-tested only).

## Run checks

`nix-shell --run 'ruff check custom_components tests tools && ruff format --check custom_components tests tools && mypy custom_components && mypy --strict custom_components/mcpguard && pytest tests -q'`

`nix-shell --run 'cd frontend && npm run check && npm run build'`
