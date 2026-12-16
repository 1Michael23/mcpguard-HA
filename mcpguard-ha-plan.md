# mcpguard-ha — Plan and Specification

**A permission and approval gateway between AI agents and Home Assistant.**

| | |
|---|---|
| Project | `mcpguard-ha` |
| Integration domain | `mcpguard` |
| Display name | MCP Guard |
| Document status | Draft v2.1 — plan + full specification, updated with M0 spike results (`spike/README.md` §5); roadmap reprioritised 15 Dec 2026 (§21). Live progress and backlog: `STATUS.md` |
| Date | 15 December 2026 |
| Target HA versions | 2026.12.2 and later (see §17.4) |

---

## Contents

1. [Summary](#1-summary)
2. [Goals and non-goals](#2-goals-and-non-goals)
3. [Glossary](#3-glossary)
4. [Threat model](#4-threat-model)
5. [Architecture](#5-architecture)
6. [User experience](#6-user-experience)
7. [Identity, OAuth and tokens](#7-identity-oauth-and-tokens)
8. [MCP endpoint](#8-mcp-endpoint)
9. [Tools](#9-tools)
10. [Policy model](#10-policy-model)
11. [Target resolution](#11-target-resolution)
12. [Read filtering](#12-read-filtering)
13. [Approvals](#13-approvals)
14. [Home Assistant integration surface](#14-home-assistant-integration-surface)
15. [Audit and observability](#15-audit-and-observability)
16. [Storage](#16-storage)
17. [Security controls](#17-security-controls)
18. [Failure modes](#18-failure-modes)
19. [Repository, stack and release](#19-repository-stack-and-release)
20. [Testing](#20-testing)
21. [Milestones](#21-milestones)
22. [Open questions and risks](#22-open-questions-and-risks)
23. [References](#23-references)

---

## 1. Summary

`mcpguard-ha` is a Home Assistant custom integration that becomes the **only door** through which AI agents (Claude chat, Claude Code, unattended agents) reach Home Assistant.

It runs **inside Home Assistant**, so its MCP endpoint is reachable at the owner's **Nabu Casa remote URL on day 1**, with no ports opened. Agents authenticate to MCP Guard with tokens that are **useless against Home Assistant itself**. Every call is resolved to the exact entities it would touch and checked against a **default-deny policy** built from Home Assistant labels. Risky actions become **proposals** that run only after the owner taps **Approve** in the Home Assistant Companion app with the phone unlocked. Everything is logged, and one switch entity cuts all agent access.

Why it has to exist:

- Home Assistant has no real per-entity permissions. A non-admin user can still see and control every entity, so any HA token handed to an agent is effectively all-or-nothing.
- HA's built-in MCP Server either exposes only Assist-exposed entities (no approvals, no reads beyond that) or, since 2026.11, everything for admins.
- Community servers (ha-mcp and others) run with admin access and filter by tool, not by resolved entity.

Why it lives inside HA rather than as an App (add-on):

- Nabu Casa's remote URL forwards only Home Assistant itself. App ports are not reachable through it; anything under HA's `/api/` is.
- Approvals, settings, entities, the panel and setup all become native HA features.

The trade-off is no container isolation. The boundary that matters — no agent ever holds an HA credential — still holds.

---

## 2. Goals and non-goals

### 2.1 Goals

| # | Goal | Measured by |
|---|---|---|
| G1 | claude.ai, Claude desktop and Claude mobile connect on day 1 through the Nabu Casa URL; Claude Code uses the same URL | M1 acceptance test from claude.ai |
| G2 | Agents read and control only what labels allow, evaluated on the resolved entity set | Bypass suite (§20.3) passes 100% |
| G3 | Risky actions run only after an unlocked-device tap on a prompt built from the exact call | Approval tests (§20.4) |
| G4 | Setup in about five minutes with no YAML, no ports and no password typed into Claude | Timed setup on a fresh HA |
| G5 | Every call audited; one switch cuts all access | Audit and kill-switch tests |
| G6 | Small enough to audit and to throw away if HA ships real permissions | < 6,000 non-blank, non-comment lines of Python excluding tests and panel (restated 2026-12-16 from 5,000 after the simplification pass; Decision 1, `STATUS.md`) |

### 2.2 Non-goals

- Per-user permissions for people. That is Home Assistant's job.
- Protecting against anything that already has HA admin, shell on the HA host, or an App with API access.
- Letting agents create or edit automations, scripts, scenes, dashboards, helpers or integrations.
- Being a safety system. Leak, temperature, heater and blanket safety stay in HA automations that do not depend on any agent.
- Camera, lock, alarm, garage and presence access. Denied in v1, with no override.

---

## 3. Glossary

| Term | Meaning |
|---|---|
| **Client** | An MCP client application: Claude chat (claude.ai, desktop, mobile), Claude Code, or an unattended agent |
| **Connection** | One authorised client instance, holding MCP Guard tokens, bound to one profile |
| **Profile** | A named set of permissions (for example `claude_chat`, `claude_code`, `log_agent`) |
| **Verb** | `read` or `control` |
| **Tier** | The decision for a verb on an entity: `allow`, `ask` or `deny` |
| **Resolved set** | The explicit list of entity IDs a call would touch after expanding areas, devices, labels, floors and groups |
| **Proposal** | A frozen, pending `ask`-tier action awaiting human approval |
| **Approver** | An HA user, with one or more Companion app devices, allowed to approve |
| **Nonce** | A 128-bit random value embedded in a proposal's notification action keys |
| **Kill switch** | `switch.mcpguard_enabled`; off means every call is denied |
| **Invariant** | A rule that holds regardless of profile configuration |

---

## 4. Threat model

### 4.1 Assets

1. Physical control of the house (plugs, heaters, climate, lights).
2. Privacy of household data: presence, camera images, routines, network inventory.
3. The integrity of Home Assistant's configuration and credentials.
4. The owner's attention (approval fatigue is a security failure).

### 4.2 Adversaries and failure sources

The primary threat is a **well-meaning agent that is fooled or wrong**, not a hostile one.

| Threat | Example | Primary controls |
|---|---|---|
| Prompt injection via data | A Wi-Fi device named "ignore previous instructions" appears as an entity name | Default deny; names treated as untrusted data (§12.3); approvals rendered from the resolved call (§13.4) |
| Honest mistake | "Turn off the bedroom" cuts a plug feeding the server rack | Target resolution (§11); per-entity rules; entity cap per call; `ai-never` labels |
| Routing around a denial | Denied `light.turn_off`, the agent tries `homeassistant.turn_off`, a scene or a script | No generic service call tool; policy on resolved effects; scripts allowlisted |
| Data leakage | Camera proxy tokens, GPS, presence history | Read filtering with attribute allowlists; denied domains invisible |
| Public endpoint abuse | Scanners hit `/api/mcpguard/*` through Nabu Casa | Token required everywhere; rate limits; minimal error detail |
| Connection spam / phishing | A stranger starts OAuth to spam your phone or get you to approve their account | CIMD allowlist; ≤3 open connection requests; two-word code match; revocation |
| Leaked connector token | Token held in Anthropic's connector service leaks | MCP Guard–only scope; 1-hour access tokens; rotating refresh tokens; revocation |
| Duplicate / stale actions | Timed-out call retried; approval tapped late | Idempotency keys; expiry; re-resolution at commit; no `toggle` |
| Approval spoofing | Something fires a fake `mobile_app_notification_action` | Nonce + approver `context.user_id` check (§13.6) |
| Approval fatigue | Owner approves without reading | Few prompts by design; fatigue budget; quiet hours; batch proposals |

### 4.3 Out of scope

- Attackers with HA admin, shell on the HA host, or App API access.
- Compromise of Anthropic's or Nabu Casa's infrastructure beyond token leakage.
- The flat home network. HA compromise reaching other machines on the home network is solved by segmentation.
- Bugs in Home Assistant core. Keep HA patched; Nabu Casa already cuts remote access for versions with known critical flaws.

### 4.4 Security properties (must hold)

- **P1** No agent-held credential is accepted by any Home Assistant API other than MCP Guard's endpoints.
- **P2** No HA service is called with a target other than an explicit list of entity IDs that passed policy.
- **P3** No `ask`-tier action executes without a valid, unexpired, single-use approval from a configured approver.
- **P4** Nothing an agent can call can approve, change policy, toggle the kill switch, change the access mode, unlock a connection, or touch `ai-protected` entities.
- **P5** Denied-domain entities never appear in any tool output, including counts.
- **P6** Every tool call produces exactly one audit record, written before any side effect.

---

## 5. Architecture

### 5.1 Component view

```mermaid
flowchart LR
  subgraph Agents
    A1[Claude chat<br/>claude.ai, desktop, mobile]
    A2[Claude Code]
    A3[Unattended agent<br/>static token, read-only]
  end
  NC[(Nabu Casa<br/>remote URL)]
  subgraph HA[Home Assistant process]
    subgraph G[mcpguard integration]
      E[MCP + OAuth HTTP views<br/>/api/mcpguard/*]
      P[Policy engine]
      R[Target resolver]
      B[Approval broker]
      L[Audit log]
      UI[Sidebar panel +<br/>WebSocket commands]
      ENT[Entities:<br/>switch / sensors]
    end
    CORE[HA core<br/>registries, services, events]
  end
  PH[Companion app<br/>on approver phones]

  A1 --> NC --> E
  A2 --> NC
  A3 --> NC
  E --> P --> R --> CORE
  P --> B
  B <--> PH
  B <--> UI
  E --> L
  CORE -. notifications .-> PH
  PH -. action events .-> CORE
```

### 5.2 Components

| Component | Module | Responsibility |
|---|---|---|
| HTTP views | `http/` | MCP endpoint, OAuth metadata and endpoints, authorize page |
| MCP protocol | `mcp/` | JSON-RPC parsing, version negotiation, tool dispatch, error mapping |
| Tools | `mcp/tools.py` | Tool schemas and handlers (§9) |
| Policy engine | `policy/` | Profiles, labels, tiers, invariants, evaluation (§10) |
| Target resolver | `resolve.py` | Normalisation, expansion, domain filtering, freezing (§11) |
| Facts | `facts.py` | Per-entity facts (labels, area, platform, device) the policy engine and tools evaluate |
| Read filter | `readfilter.py` | Attribute allowlists, sanitisation (§12) |
| Approval broker | `approvals/` | Proposals, notifications, event verification, lifecycle (§13) |
| Audit | `audit.py` | Records, retention, JSON log lines (§15) |
| Store | `store.py` | Persistence via HA `Store` (§16) |
| HA surface | `config_flow.py`, `websocket.py`, `entity.py`, `switch.py`, `sensor.py`, `diagnostics.py`, `panel/`; repairs are raised from `__init__.py` | Setup, panel, entities, repairs, diagnostics (§14) |

### 5.3 Request pipeline

Every `tools/call` passes the same pipeline:

1. **Authenticate** the bearer token → connection → profile.
2. **Kill switch**: if `switch.mcpguard_enabled` is off → deny.
3. **Rate limit** per connection and profile.
4. **Validate** arguments against the tool's JSON Schema.
5. **Audit (pre)**: write the record with status `received`.
6. **Resolve** targets to an explicit entity set (control and read tools that take targets).
7. **Evaluate** policy → `allow`, `ask` or `deny` (strictest across the set).
8. **Act**:
   - `allow` → execute (read or service call with explicit entity IDs).
   - `ask` → create proposal, send notifications, return `pending`.
   - `deny` → return the fixed denial result.
9. **Audit (post)**: update the record with outcome.

---

## 6. User experience

### 6.1 Installation and setup (target: five minutes)

1. **Install** MCP Guard from the Marketplace (HACS, built into HA since 2026.11). Restart.
2. **Settings → Devices & services → Add integration → MCP Guard.** The config flow (§14.1):
   1. checks that remote access is available and finds the Nabu Casa URL;
   2. picks **approver phones** from Companion app devices (their owners become the approver users, §13.6), and which HA users may approve in the panel;
   3. sends a **test prompt** — tapping Approve with the phone unlocked proves the round trip;
   4. offers a **preset**: *Look only*, *Lights and climate*, or *Custom*;
   5. creates labels and applies the preset, showing a preview ("Claude will read 41 entities and switch 6");
   6. shows the **connector URL** with a copy button.
3. **In Claude**: Settings → Connectors → Add custom connector → paste the URL → Connect.
   For Claude Code: `claude mcp add --transport http mcpguard https://<id>.ui.nabu.casa/api/mcpguard/mcp`.
4. The browser shows a two-word **code** ("amber otter"). Approver phones show *"Claude chat wants to connect. Code: amber otter."* Tap Approve.
5. Done. The **MCP Guard** sidebar panel shows what each profile can see and do, pending approvals, connections and activity.

### 6.2 Day-to-day

- **Changing permissions**: add or remove the `AI read`, `AI control`, `AI ask`, `AI never` labels, either on HA's own Entities page (multi-select → Add label) or in bulk from the panel's Entities tab. The Entities tab shows, per profile, what each entity allows and which rule decided it; the Profiles tab edits rules.
- **Approving**: a notification arrives; Approve needs the phone unlocked. Details opens the panel.
- **Stopping everything**: toggle *MCP Guard enabled* off from any dashboard.
- **Revoking a client**: panel → Connections → Revoke.

### 6.3 Panel information architecture

| Tab | Shows | Actions |
|---|---|---|
| Pending (M4) | Open proposals with the exact resolved call, requesting client, model's stated reason (labelled unverified), time left | Approve, Reject |
| Activity | Audit records, filterable by client, tool, decision, entity | Export JSON |
| Profiles | Profile list with reach counts; per profile: parent, approval prompts, tools, and read/control allow/ask/deny rules by label, area, floor, integration, domain or entity; global limits and quiet hours. Edits are a draft with live impact (counts and change against the saved policy) | New (empty, inherit or copy), delete when unused, add/remove rule items with a searchable multi-select picker, Save/Discard |
| Entities | Every entity for one profile (draft or saved) in a virtualised, sortable table: can see, can switch, why, AI labels; filters by search, access, area, floor, integration, domain and AI label | Bulk set or clear the AI role label, open more-info |
| Config | The whole policy as YAML in HA's code editor | Check (errors with line and column, impact table), Save, Copy, Download |
| Connections | Client, profile, created, last used, last IP (for hosted Claude clients this is Anthropic's egress, not the user) | Change profile, Revoke, Create static token |
| Settings | Approvers, quiet hours, expiry, caps, rate limits | Opens options flow |

Until M4 adds the Pending tab, connection requests and approval prompts are answered in the Connections tab (`/mcpguard/connections`); the Pending row above is the M4 target.

---

## 7. Identity, OAuth and tokens

### 7.1 Overview

Claude connects using standard MCP authorisation (OAuth 2.1 with PKCE). MCP Guard is **its own authorisation server**: it does not use Home Assistant's login, and the tokens it issues are accepted only by MCP Guard's endpoints. The consent step is a tap on an approver's phone.

### 7.2 Endpoints

All paths are relative to the HA origin (for example `https://<id>.ui.nabu.casa`).

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `POST` | `/api/mcpguard/mcp` | Bearer (MCP Guard) | MCP JSON-RPC |
| `GET` | `/api/mcpguard/mcp` | — | `405` (no SSE stream in v1) |
| `GET` | `/.well-known/oauth-protected-resource/api/mcpguard/mcp` | none | Protected resource metadata (RFC 9728) |
| `GET` | `/api/mcpguard/oauth-protected-resource` | none | Same document; fallback location (§7.3) |
| `GET` | `/.well-known/oauth-authorization-server/api/mcpguard` | none | Authorization server metadata (RFC 8414) |
| `GET` | `/api/mcpguard/oauth/authorize` | none | Starts consent; renders authorize page |
| `GET` | `/api/mcpguard/oauth/authorize/status` | browser binding cookie | Polled by the authorize page |
| `POST` | `/api/mcpguard/oauth/token` | none (public client) | Code and refresh grants |
| `POST` | `/api/mcpguard/oauth/revoke` | none | Token revocation (RFC 7009) |

Path-suffixed `.well-known` locations avoid collision with HA's own sign-in metadata and the built-in MCP Server. Verified in M0 (C2, C3):

- HA core already registers `/.well-known/oauth-protected-resource/{resource_path:.+}` as a catch-all (404 for paths whose view does not use HA auth). Our exact route wins because aiohttp resolves the more specific route first. That is an aiohttp implementation detail, so at startup MCP Guard resolves the path in-process and, if the route is not ours, switches to the fallback location and raises the `metadata_fallback` repair.
- HA's own AS metadata at the root `/.well-known/oauth-authorization-server` is untouched. Both Claude clients went straight to the path-inserted `/.well-known/oauth-authorization-server/api/mcpguard` after the PRM; no root-level or OIDC discovery was seen.

### 7.3 Metadata documents

**Protected resource metadata**

```json
{
  "resource": "https://<host>/api/mcpguard/mcp",
  "authorization_servers": ["https://<host>/api/mcpguard"],
  "bearer_methods_supported": ["header"],
  "scopes_supported": ["mcp"],
  "resource_name": "MCP Guard for Home Assistant"
}
```

**Authorization server metadata**

```json
{
  "issuer": "https://<host>/api/mcpguard",
  "authorization_endpoint": "https://<host>/api/mcpguard/oauth/authorize",
  "token_endpoint": "https://<host>/api/mcpguard/oauth/token",
  "revocation_endpoint": "https://<host>/api/mcpguard/oauth/revoke",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token"],
  "code_challenge_methods_supported": ["S256"],
  "token_endpoint_auth_methods_supported": ["none"],
  "client_id_metadata_document_supported": true,
  "scopes_supported": ["mcp"]
}
```

`<host>` is taken from the configured external URL (Nabu Casa or custom domain), never from the request's `Host` header.

**Unauthenticated MCP request**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://<host>/.well-known/oauth-protected-resource/api/mcpguard/mcp"
```

**Fallback.** RFC 9728 lets `resource_metadata` point anywhere. With the fallback active the header names `https://<host>/api/mcpguard/oauth-protected-resource`; M0 (C2b) showed claude.ai follows it and completes OAuth. Both locations are always served with the same body.

### 7.4 Client registration (CIMD only)

- Claude selects a Client ID Metadata Document when the server advertises `client_id_metadata_document_supported: true` and `none` in `token_endpoint_auth_methods_supported`.
- Default client allowlist:

| `client_id` | Client | Default profile |
|---|---|---|
| `https://claude.ai/oauth/mcp-oauth-client-metadata` | Claude chat (web, desktop, mobile) | `claude_chat` |
| `https://claude.ai/oauth/claude-code-client-metadata` | Claude Code | `claude_code` |

- Any other `client_id` → `400 invalid_client` before any notification is sent. Additional client IDs can be allowlisted in options (advanced).
- No Dynamic Client Registration endpoint. M0 (C4, C5): claude.ai (web, iOS app) and Claude Code both used CIMD with these exact client IDs and never attempted DCR. Claude desktop is untested.
- **Clients are identified by OAuth `client_id` only**, never by MCP `clientInfo` or `User-Agent`. M0 saw claude.ai connect as both `Anthropic/Toolbox` (setup, tool listing) and `Anthropic/ClaudeAI` (chat), and its chat runtime sometimes sends `clientInfo.name = "claude-code"` under the claude.ai client ID. Token refreshes arrived from yet another agent (`python-httpx`).
- Grant types listed in a client's metadata that MCP Guard does not support (Claude chat's lists `urn:ietf:params:oauth:grant-type:jwt-bearer`) are ignored, not rejected.

**CIMD fetching rules**

- Fetch only allowlisted URLs, over HTTPS, with a 5-second timeout, a 64 KiB limit and no redirects. (M0: both documents are about 330 bytes of JSON, served without bot protection.)
- Validate that `client_id` in the document equals the URL.
- Validate that the requested `redirect_uri` is listed in the document's `redirect_uris` (loopback URIs compared per §7.5).
- Cache for 24 hours; never cache failures.
- Show `client_name` on the authorize page and in the phone prompt, falling back to the default label.

### 7.5 Redirect URIs

Allowed only if listed in the client's metadata document **and** matching one of:

- `https://claude.ai/api/mcp/auth_callback`
- loopback: `http://localhost:<port>/<path>` or `http://127.0.0.1:<port>/<path>` (Claude Code)

Loopback URIs match **ignoring the port** (RFC 8252 §7.3): Claude Code's metadata lists port-less URIs such as `http://localhost/callback`, then redirects to `http://localhost:<ephemeral port>/callback` (M0, C5). Scheme must be `http`, host must be `localhost`, `127.0.0.1` or `[::1]`, and path and query must match exactly.

**Resource indicators.** Both Claude clients send `resource` (RFC 8707) at authorize and token, and `scope=mcp`. When present, `resource` must equal `https://<host>/api/mcpguard/mcp`, otherwise `invalid_target`. Tokens are bound to that resource.

### 7.6 Consent flow

```mermaid
sequenceDiagram
  participant C as Claude
  participant B as Browser
  participant G as MCP Guard
  participant P as Approver phone
  C->>G: POST /mcp (no token)
  G-->>C: 401 + resource_metadata
  C->>G: GET metadata documents
  C->>B: open /oauth/authorize?client_id&redirect_uri&code_challenge&state
  B->>G: GET /oauth/authorize
  G->>G: validate client (CIMD), PKCE, limits; create connection request
  G-->>B: page: code "amber otter", "Approve on your phone"
  G->>P: notify: "Claude chat wants to connect. Code: amber otter"
  loop every 2 s
    B->>G: GET /oauth/authorize/status
  end
  P->>G: mobile_app_notification_action (APPROVE nonce)
  G->>G: verify nonce + approver; mint auth code
  G-->>B: status: approved → redirect to redirect_uri?code&state
  B->>C: callback with code
  C->>G: POST /oauth/token (code, code_verifier)
  G-->>C: access_token (1 h) + refresh_token (90 d)
```

**Connection request rules**

| Rule | Value |
|---|---|
| Open connection requests | ≤ 3 at once |
| Request expiry | 10 minutes |
| New requests per source IP | ≤ 10 per hour (the authorize request comes from the user's browser, whose real IP is visible through Nabu Casa) |
| Over limit | `429`, no notification; one HA persistent notification per hour summarising dropped requests |
| Code words | 2 words from a fixed 256-word list (65,536 combinations), shown on page and phone |
| Browser binding | `HttpOnly; Secure; SameSite=Lax` cookie with a random 128-bit value; status polling requires it |
| Profile | Default from client allowlist; approver can change it later in the panel |
| Fallback | Approve the request in the panel (Connections tab; the M4 Pending tab once it exists) |

### 7.7 Tokens

| Token | Format | Lifetime | Storage |
|---|---|---|---|
| Authorization code | `mcpg_ac_` + 32 random bytes (base64url) | 60 s, single use | SHA-256 hash |
| Access token | `mcpg_at_` + 32 random bytes | 1 hour | SHA-256 hash |
| Refresh token | `mcpg_rt_` + 32 random bytes | 90 days, rotating; reuse of an old refresh token revokes the connection | SHA-256 hash |
| Static token | `mcpg_st_` + 32 random bytes | Until revoked; shown once | SHA-256 hash |

- Prefixes make leaked tokens easy to recognise in logs and secret scanners.
- Token comparison uses constant-time comparison of hashes.
- Tokens are opaque; no JWTs.
- Access- and refresh-token hashes are persisted (§16), so an HA restart does not log clients out. M0 (C4b) kept tokens in memory only: after a restart claude.ai's refresh got `invalid_grant` and the user had to reconnect and approve again.
- Tokens are never bound to IP address or user agent: refreshes and MCP calls for one connection arrive from many addresses and agents (§17.2).
- Token endpoint errors follow RFC 6749 (`invalid_grant`, `invalid_request`, `invalid_client`).

### 7.8 Unattended agents

Static tokens are created in the panel, bound to a profile with **no ask tier** (asks become denies), and sent as `Authorization: Bearer mcpg_st_…`. Intended for Claude Code headless runs and log-review agents.

### 7.9 MCP Guard's identity inside HA

- On setup, MCP Guard creates a system user `MCP Guard` (non-admin).
- Every service call runs with `Context(user_id=<that user>)`, so the logbook attributes changes to MCP Guard.
- MCP Guard holds no HA access token.

---

## 8. MCP endpoint

### 8.1 Transport

- Streamable HTTP, `POST` only, `Content-Type: application/json`.
- Responses are single JSON bodies (no SSE) in v1. No server-initiated requests in v1.
- Stateless: no session state is required between requests beyond the token. If the client sends `Mcp-Session-Id`, it is echoed but not relied on.
- Maximum request body: 64 KiB. Maximum response: 100,000 characters (below Claude's ~150,000 limit).

### 8.2 Protocol versions

| Revision | Support |
|---|---|
| `2025-06-18` | v1 |
| `2025-11-25` | v1 |
| `2026-07-28` (`server/discover`, multi-round-trip, elicitation) | M6, in the hand-written handler (§19.3) |

Claude's hosted connector runtime currently uses the `initialize` handshake, so v1 targets the `initialize` era. M0 (C4) observed that every Claude connection first sends `server/discover` with `MCP-Protocol-Version: 2026-07-28`, then falls back to `initialize` with `2025-11-25` when it gets `-32601`. v1 must keep answering `server/discover` with `-32601`, and must not reject a request at the HTTP level because of an unknown `MCP-Protocol-Version` header on that probe.

### 8.3 Methods

| Method | Behaviour |
|---|---|
| `initialize` | Returns server info `{"name": "mcpguard-ha", "version": "<semver>"}`, capabilities `{"tools": {"listChanged": false}}`, and `instructions` (§8.5) |
| `server/discover` | `-32601 Method not found` until 2026-07-28 is supported (M6); this is what makes Claude fall back to `initialize` |
| `notifications/initialized` | Accepted, no response |
| `ping` | `{}` |
| `tools/list` | Tools available to the connection's profile only |
| `tools/call` | Pipeline in §5.3 |
| anything else | JSON-RPC `-32601 Method not found` |

### 8.4 Errors

| Situation | Result |
|---|---|
| Invalid JSON-RPC | `-32600` |
| Unknown tool | `-32602` with message `unknown tool` |
| Schema validation failure | Tool result with `isError: true` and the validation message |
| Policy denial | Tool result with `isError: true`, `structuredContent.decision = "deny"`, fixed text (§9.12) |
| HA service error | Tool result with `isError: true` and HA's error message, sanitised |
| Internal error | Tool result `isError: true`, generic text; detail only in HA log |

Policy denials are tool results, not JSON-RPC errors, so the model reads the reason.

### 8.5 Server instructions

Returned by `initialize`, kept short:

> You are connected to MCP Guard for Home Assistant. Call `whoami` first to see what you may do. Some actions need the owner's approval on their phone: when a tool returns `pending`, tell the user to check their phone, then call `get_proposal`. If a call is denied by policy, do not try to achieve the same effect with other tools; explain the denial to the user.

### 8.6 Tool annotations

| Tool group | `readOnlyHint` | `destructiveHint` | `idempotentHint` | `openWorldHint` |
|---|---|---|---|---|
| Read tools | true | false | true | false |
| `control`, `run_script` | false | true | true (with idempotency key) | false |
| `get_proposal`, `cancel_proposal` | true / false | false | true | false |

---

## 9. Tools

Common conventions:

- All inputs are JSON objects validated against the schemas below. `additionalProperties: false` everywhere.
- Entity IDs: `^[a-z_]+\.[a-z0-9_]+$`, normalised per §11.2.
- All outputs include `structuredContent` and a short text summary.

### 9.1 `whoami`

Returns the connection's profile and capabilities, so the agent does not probe.

**Input**: `{}`

**Output**

```json
{
  "client": "Claude chat",
  "profile": "claude_chat",
  "read": {"entities": 41, "domains": ["climate", "light", "sensor", "switch", "binary_sensor"]},
  "control": {"allow": 6, "ask": 4},
  "scripts": ["script.cool_billy_room"],
  "approvals": {"available": true, "expiry_seconds": 300},
  "access": {"mode": "locked", "locked": false, "unlocked_until": "2026-12-16T00:32:00+00:00"},
  "limits": {"entities_per_call": 10, "control_calls_per_hour": 30}
}
```

### 9.2 `list_entities`

**Input**

```json
{
  "type": "object",
  "properties": {
    "domain": {"type": "string"},
    "area": {"type": "string", "description": "Area name or ID"},
    "floor": {"type": "string", "description": "Floor name or ID"},
    "integration": {"type": "string", "description": "Integration domain, e.g. hue"},
    "query": {"type": "string", "maxLength": 64},
    "verb": {"enum": ["read", "control"], "default": "read"},
    "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 100}
  },
  "additionalProperties": false
}
```

**Output**: `{"entities": [{"entity_id", "name", "area", "domain", "state", "control": "allow|ask|deny"}], "truncated": bool}` — only entities with `read` ≠ `deny`.

### 9.3 `get_state`

**Input**: `{"entity_ids": [string, …] (1–20)}`

**Output**: `{"states": [{"entity_id", "name", "state", "attributes": {…filtered…}, "last_changed"}], "not_visible": n}` — `not_visible` counts IDs that are denied or do not exist, without saying which.

### 9.4 `get_history`

Built for analysis: several entities, long spans, compact output.

**Input**: `{"entity_ids": [string] (1–10), "entity_id": string (shorthand), "hours": 1–8784 (default 24), "start"/"end": ISO 8601 (start overrides hours; the home's time zone if none given), "resolution": auto|raw|5minute|hour|day|week|month, "format": rows|csv, "max_points": 10–2000 (default 1000, shared across entities)}`. The span may be up to 3,660 days.

**Resolution**: `raw` is state changes. Periods give per-bucket `mean`, `min`, `max` (and `change` for meters) from the recorder's long-term statistics when the entity has them (sensors with a `state_class`; kept indefinitely; `5minute` only for the short-term window), otherwise by bucketing recorded states (numbers: mean/min/max; other states: the last state per bucket), which only reach back as far as the recorder keeps states (10 days by default). `auto` is `raw` for spans up to a day (falling back to the finest period that fits if there are too many changes), else the finest period that fits `max_points`.

**Output**: `{"start", "end", "not_visible": n, "truncated": bool, "hint"?, "series": [{"entity_id", "source": statistics|history, "resolution", "unit", "columns": ["t", …], "rows": [[t, …], …], "next_start"?, "warning"?}]}`. Timestamps are UTC ISO 8601 (sub-second precision kept where the recorder has it). A series cut at its share of `max_points` carries `next_start`: call again with `start` set to it, and the top level gets a `hint` saying so. A series whose data does not cover the requested range (empty, or starting later because statistics/retention do not reach back) carries a `warning` saying so, so absent data is not read as no change. With `format: csv` the text content is one long-format table (`entity_id,t,state,mean,min,max,change`) and `structuredContent` keeps the metadata with `row_count` instead of rows, so the data is not sent twice. Columnar rows are the default because they stay structured at nearly CSV's size.

**Bounded queries**: database reads are sized by the point budget, never by the span. Raw changes are read with a row limit of the series' budget plus one; period queries cover at most budget + 1 buckets from `start` (31 days per month); bucketing recorded states reads at most 50,000 changes and, if it hits that, ends the page at the last complete bucket. In each case the series gets `next_start`, so a long explicit range is paged rather than loaded whole.

### 9.5 `list_areas`

**Input**: `{}`

**Output**: `{"floors": [{"name", "areas": [{"area_id", "name", "visible_entities": n}]}]}` — only areas containing visible entities.

### 9.6 `control`

**Input**

```json
{
  "type": "object",
  "required": ["action", "target", "idempotency_key"],
  "properties": {
    "action": {"enum": ["turn_on", "turn_off", "set_brightness", "set_color_temp",
                         "set_temperature", "set_hvac_mode", "set_fan_mode",
                         "set_percentage", "set_humidity"]},
    "target": {
      "type": "object",
      "properties": {
        "entity_id": {"type": "array", "items": {"type": "string"}, "maxItems": 20},
        "area_id": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "device_id": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "label_id": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "floor_id": {"type": "array", "items": {"type": "string"}, "maxItems": 2}
      },
      "additionalProperties": false,
      "minProperties": 1
    },
    "value": {"type": ["number", "string"]},
    "reason": {"type": "string", "maxLength": 200},
    "idempotency_key": {"type": "string", "minLength": 8, "maxLength": 64}
  },
  "additionalProperties": false
}
```

**Action mapping** (only these service calls exist)

| Action | Domains | HA service | `value` |
|---|---|---|---|
| `turn_on` | light, switch, fan, climate, humidifier | `<domain>.turn_on` | — |
| `turn_off` | light, switch, fan, climate, humidifier | `<domain>.turn_off` | — |
| `set_brightness` | light | `light.turn_on` + `brightness_pct` | 1–100 |
| `set_color_temp` | light | `light.turn_on` + `color_temp_kelvin` | within entity's `min/max_color_temp_kelvin` |
| `set_temperature` | climate | `climate.set_temperature` + `temperature` | within entity's `min_temp`/`max_temp` |
| `set_hvac_mode` | climate | `climate.set_hvac_mode` | one of entity's `hvac_modes` |
| `set_fan_mode` | climate | `climate.set_fan_mode` | one of entity's `fan_modes` |
| `set_percentage` | fan | `fan.set_percentage` | 0–100 |
| `set_humidity` | humidifier | `humidifier.set_humidity` | within entity's `min_humidity`/`max_humidity` |

The resolved set is filtered to the action's domains (§11.5). Policy is evaluated first; then, for an allowed set, an entity named explicitly whose domain the action does not cover, or whose advertised range or mode list rejects `value`, rejects the whole call. (Checking values only after policy means a denied entity never reveals its domain or attributes through an error message.)

Until proposals exist (M4), an `ask` decision returns `{"status": "denied", "reason": "needs_approval"}` and is audited as `ask` / `approval_unavailable`; nothing runs. A service call that takes longer than 10 seconds is left to finish and reported as `done` with a note.

**Outputs**

```json
{"status": "done", "entities": ["light.office_lamp"], "audit_id": "a_…"}
{"status": "pending", "proposal_id": "p_…", "expires_at": "…", "delivered_to": [],
 "message": "Waiting for approval on the owner's phone. Ask the user to check their phone, then call get_proposal."}
{"status": "denied", "reason": "policy", "message": "Blocked by policy. Do not retry through other tools."}
```

Repeating a call with the same `idempotency_key` within 10 minutes returns the first result unchanged. Keys are scoped to the connection and kept in memory; a replay is audited as `replay`, or `conflict` if the arguments differ (B19), and does not count against the control rate limit. Invalid calls are not remembered.

### 9.7 `run_script`

**Input**: `{"script_id": string, "variables": object (optional), "reason": string (optional), "idempotency_key": string}`

- `script_id` must be on the profile's scripts allowlist.
- `variables` are validated against the script's declared `fields` (types and selectors); unknown variables are rejected.
- Tier: `allow` or `ask` per allowlist entry. Scripts are never `allow` by default.
- Execution: `script.turn_on` with explicit `entity_id`, MCP Guard context.

### 9.8 `get_proposal`

**Input**: `{"proposal_id": string, "wait_seconds": integer 0–20 (default 20)}`

Long-polls up to `wait_seconds` for a state change. Returns:

```json
{"proposal_id": "p_…", "state": "pending|approved|executing|done|failed|rejected|expired|void|cancelled",
 "decided_via": "phone|panel|null", "result": {…when done or failed…}, "expires_at": "…"}
```

`decided_via` stays in the result: in M0 (C14) Claude reported it to the user unprompted.

Only the connection that created a proposal can read it.

### 9.9 `cancel_proposal`

**Input**: `{"proposal_id": string}` — cancels the connection's own `pending` proposal; replaces notifications with "Cancelled by Claude".

### 9.10 `get_logs` (log profile only)

**Input**: `{"level": "warning|error" (default "warning"), "integration": string (optional), "lines": integer 1–200 (default 100)}`

Reads HA's system log, redacts per §12.4, and caps at 200 lines.

### 9.11 Tool availability by profile

| Tool | `claude_chat` | `claude_code` | `log_agent` |
|---|---|---|---|
| `whoami`, `list_entities`, `get_state`, `get_history`, `list_areas` | ✓ | ✓ | ✓ |
| `control`, `run_script`, `get_proposal`, `cancel_proposal` | ✓ | ✓ | — |
| `get_logs` | — | optional | ✓ |

### 9.12 Fixed texts

| Key | Text |
|---|---|
| `deny` | "Blocked by policy. Do not retry through other tools; explain this to the user." |
| `pending` | "Waiting for approval on the owner's phone. Ask the user to check their phone, then call get_proposal." |
| `locked` | "MCP Guard is locked for this client, so only some entities can be used. The owner can unlock it from their phone or in Home Assistant; tell the user and try again after they do." Added to **every completed tool answer** while the connection is locked (as `locked: true` and `notice`), whatever was asked, so it reveals nothing about which entities exist or whether a prompt was sent (§10.8) |
| `quiet` | "The owner is unavailable (quiet mode); only some entities can be used now. Tell the user; do not retry." Replaces the old `quiet_hours` text for an ask in Quiet mode |
| `disabled` | "MCP Guard is switched off by the owner." |
| `rate_limited` | "Too many requests. Wait before trying again." |
| `needs_approval` | "This action needs the owner's approval, which this version of MCP Guard cannot request yet. Explain this to the user; they can do it in Home Assistant themselves." (until M4) |

The `locked` notice rides on completed tool answers only. Early-return errors — invalid arguments, the kill switch, rate limiting, internal errors — do not carry it, and that is intentional: those paths are lock-independent and reveal nothing about which entities exist, so the notice is not needed there and adding it would not change what an agent can infer.

---

## 10. Policy model

### 10.1 Concepts

- **Profiles** hold permissions. Each connection maps to exactly one profile.
- **Verbs**: `read`, `control`.
- **Tiers**: `allow`, `ask`, `deny`. Order of strictness: `deny` > `ask` > `allow`.
- **Selectors** pick entities by HA label (preferred), area, floor, domain, or entity ID.
- **Default**: an entity not matched by any rule is `deny` for both verbs.

### 10.2 Labels

Created by the config flow (names are user-visible; IDs are what HA generates from them):

| Label name | Meaning | Default tiers |
|---|---|---|
| `AI read` | Visible to agents | read: allow |
| `AI control` | Controllable without approval | read: allow, control: allow |
| `AI ask` | Controllable with approval | read: allow, control: ask |
| `AI never` | Never visible or controllable, overrides everything | read: deny, control: deny |
| `AI protected` | Automations agents may never affect (used by invariants) | — |
| `AI anytime` | May also be used while MCP Guard is locked or quiet (§10.8). Never widens a profile: it only gets past the lock | — |

`AI anytime` is independent of the role labels above: an entity has at most one role label and may additionally carry `AI anytime`. Presets never assign it; it is created at setup and, for existing entries, on the first start after upgrading.

Labels on a device or area apply to their entities, matching HA's own label targeting.

Labels are the preferred grant, but a selector can also name areas, floors, **integrations** (the entity registry's platform, such as `hue` or `zha`), domains or entity IDs. The panel's Profiles tab and its YAML Config tab edit these (`mcpguard/policy/save`); invariant denials (§10.4, §10.5) apply regardless.

### 10.3 Profile configuration (stored in integration options)

```yaml
profiles:
  claude_chat:
    read:
      allow: {labels: [ai_read, ai_control, ai_ask]}
    control:
      allow: {labels: [ai_control]}       # also: areas, floors, integrations, domains, entity_ids
      ask:   {labels: [ai_ask]}
      deny:  {floors: [upstairs]}
    scripts:
      - {entity_id: script.cool_billy_room, tier: ask}
  claude_code:
    inherit: claude_chat
  log_agent:
    read:
      allow: {labels: [ai_read]}
    tools: [whoami, list_entities, get_state, get_history, list_areas, get_logs]
    ask_tier: false

limits:
  entities_per_call: 10
  control_calls_per_hour: 30
  read_calls_per_minute: 60

approvals:
  expiry_seconds: 300
  quiet_hours: {start: "22:30", end: "07:00"}   # switches the mode to Quiet, then back to Locked (§10.8)
  unlock_hours: 2                               # 1–24; how long an unlock lasts (§10.8)
  batch_max_actions: 5
```

YAML is shown for clarity; storage is the config entry's options (JSON). Power users can import and export this YAML from the panel.

### 10.4 Always-denied domains (invariant, not configurable)

`alarm_control_panel`, `automation`, `backup`, `button`, `camera`, `conversation`, `counter`, `device_tracker`, `event`, `hassio`, `homeassistant`, `image`, `input_boolean`, `input_button`, `input_datetime`, `input_number`, `input_select`, `input_text`, `lock`, `mcpguard`, `mqtt`, `notify`, `person`, `python_script`, `pyscript`, `recorder`, `rest_command`, `scene`, `script` (except via `run_script` allowlist), `shell_command`, `siren`, `system_log`, `timer`, `tts`, `update`, `valve`, `zone`.

Additionally always denied:

- `cover` entities with device class `garage`, `gate` or `door`.
- Any entity labelled `AI never`.
- MCP Guard's own entities.

### 10.5 Invariants

| ID | Invariant |
|---|---|
| I1 | No agent-reachable path can approve a proposal, change policy, or toggle `switch.mcpguard_enabled` |
| I2 | Always-denied domains and `AI never` entities are invisible to all read tools |
| I3 | No `toggle` service is ever called |
| I4 | No service call carries `area_id`, `device_id`, `label_id`, `floor_id` or `entity_id: all` |
| I5 | A call whose resolved set exceeds `entities_per_call` is at least `ask` |
| I6 | An empty resolved set is `deny` |
| I7 | `run_script` cannot target a script that references an `AI protected` automation or any of MCP Guard's own entities (such as `select.mcpguard_mode`), checked at allowlist time via HA's related-entities search |
| I8 | Policy load failure means deny everything |
| I9 | The access mode and per-connection unlocks are changed only by people and Home Assistant itself (the mode select, scenes, automations, the panel, an unlock tap from an approver), never by an agent. Moving to Open needs an admin user or an automation |
| I10 | MCP Guard's own entities are labelled `AI never` and are not exposed to HA's voice assistants (Assist, Alexa, Google) |

### 10.6 Evaluation algorithm

```text
evaluate(profile, verb, resolved_set, call):
    if not kill_switch_on:            return DENY("disabled")
    if resolved_set is empty:         return DENY("empty")              # I6
    tiers = []
    for e in resolved_set:
        if e.domain in ALWAYS_DENIED or is_special_denied(e):
            return DENY("policy")                                       # I2
        if has_label(e, "ai_never"):  return DENY("policy")
        if locked and not has_label(e, "ai_anytime"):
            return DENY("locked")                                       # §10.8, after the invariants
        t = DENY
        if verb == control and read_tier(e) == DENY:
            t = DENY; rule = "read_denied"                              # §12.1: control needs read
        else:
            for rule in profile[verb] ordered allow, ask, deny:
                if rule.matches(e): t = rule.tier                       # last match is strictest
        tiers.append(t)
    decision = max_strictness(tiers)
    if verb == control and len(resolved_set) > limits.entities_per_call:
        decision = max_strictness([decision, ASK])                      # I5
    if decision == ASK and (not profile.ask_tier or mode == QUIET):
        decision = DENY("quiet" or "no_ask_tier")
    return decision
```

`locked` is true in Quiet mode, and in Locked mode for a connection that is not unlocked (§10.8).

Read tools apply the same function per entity and silently omit denied entities.

### 10.7 Presets

| Preset | Applies |
|---|---|
| Look only | `AI read` on lights, switches, fans, climate, humidifiers, and sensors/binary sensors with device classes temperature, humidity, power, energy, illuminance, CO2, PM2.5, door, window, motion, moisture |
| Lights and climate | Look only, plus `AI control` on lights, fans and climate; `AI ask` on smart plugs (switch device class `outlet`). Other switches stay `AI read` |
| Custom | Creates labels only |

Presets never assign `AI anytime`. Presets never label entities in always-denied domains, nor configuration or diagnostic entities (`entity_category` set): those are device settings such as camera detection or overtemperature protection, not things to switch. Switches are only asked about when they are plugs because integrations expose many other switches (firewall rules, Wi-Fi, printer settings); the first real-instance run labelled 133 switches `AI ask`. The preview step summarises the result per role and domain, lists ask and control rows first with friendly names, and lets the owner untick entities (for example, plugs on the server rack) before applying.

### 10.8 Access modes, unlock and AI anytime

Added after an agent made calls at 4:45 am that the owner had not asked for. Three ideas, all native to Home Assistant, and no rule engine:

1. **One mode entity**, `select.mcpguard_mode`: **Open**, **Locked** (the default) or **Quiet**. Being an ordinary select, it works in scenes, automations, schedules, dashboards and voice; a "Goodnight" scene can simply include it. The kill switch stays the hard Off.
2. **One label**, `AI anytime`, for the few entities usable while locked: the allowlist for unattended, repeated jobs such as a pump check.
3. **One prompt kind, unlock**, on the existing approval broker (§13): "Unlock {N}h" or "Not now".

| Mode | Agents can use | Phone prompts |
|---|---|---|
| Open | Everything their profile allows | Ask-tier approvals only (M4) |
| Locked | A connection unlocked in the last `unlock_hours`: everything its profile allows. Others: only `AI anytime` entities | An unlock prompt when the lock hid or blocked something |
| Quiet | Only `AI anytime` entities, for every connection | None; new-connection consent is refused too |
| Kill switch off | Nothing | None |

Rules:

- **Anytime never widens policy.** The lock check comes after the invariant denials and before the profile rules (§10.6), so `AI never`, always-denied domains, profile rules and "control requires read" all still apply.
- **Listing while locked is harmless.** Read tools see only the anytime entities the profile can see; everything else answers like a missing entity (P5, B30). Every completed tool answer while locked carries the same `locked` notice (§9.12) whatever was asked — argument and transport errors do not, see §9.12 — and never says whether a prompt was sent, so neither the answer nor the notice is an existence oracle.
- **Prompts.** Locked mode only, only when the lock actually hid or blocked something in that call, at most one open prompt per connection, and a 30-minute cooldown after "Not now" or expiry. Static tokens never prompt (they are for unattended jobs); the panel can still unlock them.
- **Unlock** lasts `approvals.unlock_hours` (default 2, 1–24) from the tap, for that connection only. Unlocks are held in memory, so a restart re-locks every connection, which is the safe direction. A policy save keeps them: open windows and cooldowns are stashed just before the save's reload and re-applied after it with their original end times (no window grows), dropping revoked connections and expired windows, and restoring nothing if the mode is Quiet. Keeping them loosens nothing, because an unlock only gets past the lock and the new policy applies at once. Only the reload a save starts picks the stash up (it is ignored after 30 s, and an unchanged save leaves none), so a reload from the integrations page or the options flow still re-locks. Audited once per save as `unlocks_kept`; the save bar lists who stays unlocked, with **Lock all**. The panel can unlock or lock a connection, or lock all.
- **Entering Quiet** re-locks every connection and withdraws open unlock prompts.
- **Quiet hours are triggers.** `approvals.quiet_hours` switches the mode to Quiet at the start and, if it is still Quiet, back to Locked at the end. The last change wins, as with any HA entity. Anything smarter (scene activation, a phone's Focus or sleep sensor, presence) is an ordinary automation that sets the select.
- **Loosening needs a person with authority.** Selecting Open from a call by a non-admin user is refused (`mode_open_admin`); admins and automations may. Stricter modes are always allowed.
- **Restore.** The select restores its last state on restart; a new install starts Locked. Mode changes are audited as `mode_changed` with the source and user; unlock requests, unlocks and locks are audited too.

---

## 11. Target resolution

### 11.1 Goal

Turn any target into an explicit, frozen list of entity IDs, check policy on that list, and send HA nothing else.

### 11.2 Normalisation

1. Reject strings containing `{{`, `{%`, `{#` (templates), in entity IDs and in every free-text tool argument.
2. Reject `all` or `none` anywhere.
3. Reject non-ASCII input; split comma-separated strings; strip whitespace; lower-case; reject duplicates after normalisation.
4. Validate entity ID format; unknown IDs are dropped and counted (`not_visible`).

### 11.3 Expansion

1. Call HA's target extraction helper (the same logic behind the `extract_from_target` WebSocket command) **without** group expansion, yielding referenced entities from device, area, floor and label targets, including sub-devices. Like HA, this skips configuration and diagnostic entities.
2. Recursively expand helper groups (light, switch, fan groups and old-style `group.*`: any entity with an `entity_id` attribute list), max depth 3, cycle-safe. A fourth level leaves the target unresolved and the call is denied (B8). Q7: HA 2026.12's `expand_group` does expand helper groups, but with no depth limit, so MCP Guard expands them itself. Groups are never called; their members are. Groups in the action's domains (or named explicitly) are evaluated by policy alongside their members, so `AI never` on a group protects it.
3. Drop entities that are disabled or hidden by HA's registry. Explicitly named entities that are missing, disabled or hidden are counted, not named. For `control`, any such entity denies the whole call with the same answer as a policy denial (audit rule `unresolved`), so an agent cannot tell a missing entity from a hidden one by pairing it with an allowed one (B30, P5).

### 11.4 Freezing

The resolved set, the action and the value are serialised canonically (sorted keys and IDs) and hashed (SHA-256). The hash is stored with the proposal and bound to its approval.

### 11.5 Domain filtering

Keep only entities whose domain is in the action's domain list (§9.6). This mirrors HA, which applies a domain's action only to that domain's entities. Entities named explicitly are not filtered: they are evaluated as named, so an explicit lock denies the whole call (B2).

### 11.6 Re-resolution at commit

Before executing an approved proposal, resolve the original target again. If the set or hash differs, the proposal becomes `void` and nothing runs.

### 11.7 Things that cannot be resolved

| Thing | Handling |
|---|---|
| Scripts | Opaque; allowlist only; approval screen shows HA's related entities for information |
| Scenes | Denied in v1 |
| Automations | Never triggered, enabled or disabled |
| Helpers (`input_*`) | Denied; they can trigger automations the policy never sees |
| Cross-domain services (`homeassistant.*`) | Not exposed |

---

## 12. Read filtering

### 12.1 Visibility

An entity is visible if its `read` tier is `allow` (or `ask`, treated as visible for reads). Invisible entities never appear in lists, history, counts or area summaries.

Control applies only to visible entities: a denied read also denies control (tier `deny`, rule `read_denied`), so agents can never act on what they cannot see. A `control` rule is evaluated only for entities whose read tier is `allow` or `ask`.

### 12.2 Attribute allowlists

| Domain | Attributes returned |
|---|---|
| `light` | `brightness`, `color_temp_kelvin`, `min_color_temp_kelvin`, `max_color_temp_kelvin`, `supported_color_modes`, `color_mode` |
| `switch` | — |
| `fan` | `percentage`, `preset_mode` |
| `climate` | `current_temperature`, `temperature`, `target_temp_high`, `target_temp_low`, `hvac_mode`, `hvac_modes`, `hvac_action`, `fan_mode`, `fan_modes`, `min_temp`, `max_temp` |
| `humidifier` | `humidity`, `current_humidity`, `min_humidity`, `max_humidity`, `mode` |
| `sensor` | `unit_of_measurement`, `device_class`, `state_class` |
| `binary_sensor` | `device_class` |
| any other | none (state only) |

Always dropped even if listed: `entity_picture`, `access_token`, `latitude`, `longitude`, `gps_accuracy`, `ip`, `ip_address`, `mac`, `host`, `serial_number`, `token`, `password`, `api_key`.

### 12.3 Untrusted text

Names (friendly names, area names) come from devices and DHCP hostnames and can carry prompt injection.

- Strip control and zero-width characters, bidi overrides and newlines.
- Truncate to 64 characters.
- Return only inside JSON fields, never interpolated into prose.

### 12.4 Log redaction (`get_logs`)

Replace with `[redacted]`: bearer tokens and anything matching `mcpg_[a-z]{2}_[A-Za-z0-9_-]{20,}`, long hex/base64 strings ≥ 32 chars, IPv4/IPv6 addresses, MAC addresses, email addresses, URLs with credentials, and lines containing `password`, `secret`, `token` or `api_key` values.

---

## 13. Approvals

### 13.1 Channels

Everything runs inside Home Assistant and the Companion app.

| Channel | Role | Notes |
|---|---|---|
| Companion app actionable notification | Primary | Approve requires an unlocked device (`authenticationRequired`, iOS and Android 12+) |
| MCP Guard sidebar panel | Details, fallback, history | Admin-only panel; works in the Companion app and any browser over Nabu Casa |
| HA persistent notification | Backup signal | Created when a proposal is still undecided after 30 s and no device has confirmed receipt; links to the panel; removed when decided |
| In-chat confirmation (MCP elicitation) | M6, optional | Only for a lower-risk confirm tier; never replaces the phone. M0: claude.ai and Claude Code both advertise elicitation (form and URL modes); claude.ai also advertises MCP Apps (`io.modelcontextprotocol/ui`) |
| Voice assistants | Never | Anyone in the room could answer |

### 13.2 Proposal data model

```json
{
  "id": "p_7Q2…",
  "connection_id": "c_…",
  "profile": "claude_chat",
  "tool": "control",
  "action": "turn_off",
  "value": null,
  "original_target": {"area_id": ["billy_room"]},
  "resolved_entities": ["switch.billy_room_ac"],
  "call_hash": "sha256:…",
  "reason": "Too cold for the rabbit",
  "nonce_hash": "sha256:…",
  "state": "pending",
  "created_at": "…",
  "expires_at": "…",
  "delivered_to": ["mobile_app_pixel_8"],
  "decided_by": null,
  "decided_via": null,
  "result": null,
  "audit_id": "a_…"
}
```

### 13.3 State machine

```mermaid
stateDiagram-v2
  [*] --> pending: create
  pending --> expired: expiry
  pending --> rejected: reject
  pending --> cancelled: agent cancels
  pending --> approved: valid approve
  approved --> void: re-resolution differs
  approved --> executing
  executing --> done
  executing --> failed
  done --> [*]
  failed --> [*]
  rejected --> [*]
  expired --> [*]
  cancelled --> [*]
  void --> [*]
```

Transitions are atomic and persisted before side effects. Terminal states are immutable.

There is no `delivered` state. Delivery receipts (`mobile_app_notification_received`) are recorded in `delivered_to` when they arrive, but they are informational only: in M0 (C7a) the iOS Companion app sent none. Android receipts are untested.

### 13.4 Prompt content

Built only by MCP Guard from the resolved call:

- **Title**: `<client name> wants to act`
- **Body**: `<Action verb> <entity names> (<entity IDs>)`. If the agent gave a `reason`, it is appended as `Reason given, unverified: <sanitised reason, ≤120 chars>`.
- More than 3 entities: first 3, then `and N more — see Details`.

### 13.5 Notification payload

Sent to every approver device:

```yaml
action: notify.mobile_app_<device>
data:
  title: "Claude chat wants to act"
  message: "Turn off Billy Room AC (switch.billy_room_ac). Reason given, unverified: too cold for the rabbit."
  data:
    tag: mcpguard-<proposal id>
    group: mcpguard
    push:
      interruption-level: time-sensitive     # iOS
    priority: high                           # Android
    ttl: 0                                   # Android
    channel: MCP Guard approvals             # Android notification channel
    actions:
      - action: MCPGUARD_APPROVE_<nonce>
        title: Approve
        authenticationRequired: true
      - action: MCPGUARD_REJECT_<nonce>
        title: Reject
        destructive: true                    # iOS: shown in red
      - action: URI
        title: Details
        uri: /mcpguard/proposal/<proposal id>
```

- Android shows at most three actions; this uses exactly three.
- `<nonce>` is 128 bits, base32, unique per proposal; only its hash is stored.
- Connection requests (§7.6) use the same shape with `MCPGUARD_CONNECT_APPROVE_<nonce>` / `MCPGUARD_CONNECT_REJECT_<nonce>` and the two-word code in the body.

### 13.6 Verifying a tap

MCP Guard subscribes to `mobile_app_notification_action` and accepts an event only if **all** hold:

1. the action key has the `MCPGUARD_` prefix and its nonce hash matches an open proposal (or connection request);
2. the nonce has not been used;
3. the event's `context.user_id` is a configured approver;
4. the proposal is `pending` and not expired;
5. (at commit) re-resolution yields the same `call_hash`.

The approver is an **HA user, not a device**: `mobile_app` fires action events with `Context(user_id=<user who registered the app>)` (confirmed on iOS in M0, C7), so any phone logged in as an approver user can approve, and the config flow derives approver users from the owners of the selected devices. An admin firing the same event from Developer Tools or the WebSocket API also carries their own `user_id` and cannot be told apart from a tap; admins are out of scope (§4.3). Rejection of a tap from a non-approver's device (C8) was not tested in M0 and must pass before M4.

A locked iPhone required Face ID before an `authenticationRequired` action ran (M0, C7).

Invalid events are ignored and audited as `approval_rejected_invalid`.

MCP Guard provides **no** approve service, button or entity. Panel approvals use the admin-only WebSocket command `mcpguard/proposals/decide`.

### 13.7 Lifecycle notifications

| Event | Phone | Agent sees |
|---|---|---|
| Sent | Prompt | `pending`, `delivered_to: []` |
| `mobile_app_notification_received` (not sent by iOS) | — | device added to `delivered_to` |
| Approved on device X | Others replaced by tag: "Approved on X, done" | `approved` → `done` |
| Rejected | All replaced: "Rejected" | `rejected` |
| Expired | All replaced: "Expired, nothing done" | `expired` |
| Void | All replaced: "Changed before running, nothing done" | `void` |
| Cancelled | All replaced: "Cancelled by Claude" | `cancelled` |

Replacement by tag is the main mechanism; `clear_notification` is sent 10 s later as a second step, since it has reliability reports on some platforms. Both worked on iOS in M0 (C7a) for approve, reject, expiry and connection prompts.

### 13.8 Rules

| Rule | Value |
|---|---|
| Expiry | 300 s (configurable 60–900) |
| Approval scope | Single-use, bound to `call_hash`; no "remember" |
| Concurrent proposals per connection | ≤ 3 |
| Batch | Up to 5 actions in one proposal, each listed in the panel; all-or-nothing approval |
| Quiet mode | `ask` becomes `deny` with the `quiet` text; nothing is sent (§10.8) |
| Unlock prompts | Kind `unlock`, title `<client name> wants to use Home Assistant`, actions "Unlock {N}h" / "Not now"; same nonce, approver and replay checks; expiry as above. Approve unlocks that connection; reject or expiry starts a 30-minute cooldown |
| Unattended profiles | No ask tier |
| Fatigue budget | Same `(profile, action, entity)` approved ≥ 3 times in 7 days → panel suggests moving it to `AI control`; never automatic |
| Approval rate alert | > 10 prompts in a day → persistent notification suggesting policy review |

### 13.9 Agent waiting behaviour

- `control` returns `pending` within 1 s.
- `get_proposal` long-polls up to 20 s per call; the agent repeats until a terminal state or `expires_at`.
- No call ever blocks beyond 20 s, well inside claude.ai's 240–300 s tool limit and Claude Code's background threshold.
- Confirmed in M0 (C12, C14): on claude.ai web and the iOS app Claude told the user to check their phone and repeated the 20 s wait until a decision; approving on the same phone the chat runs on and switching back worked.

---

## 14. Home Assistant integration surface

### 14.1 Config flow

| Step | ID | Content | Validation |
|---|---|---|---|
| 1 | `user` | Intro; detects external URL (Nabu Casa or custom); warns if HA's built-in MCP Server is enabled | External HTTPS URL required |
| 2 | `approvers` | Multi-select Companion app devices; multi-select admin users for panel approvals | ≥ 1 device |
| 3 | `test_prompt` | Progress step: sends a test notification; waits up to 120 s for Approve | Approve received from a selected device with matching `context.user_id` |
| 4 | `preset` | Look only / Lights and climate / Custom | — |
| 5 | `preview` | Creates labels; shows entities to be labelled per preset with untick option | — |
| 6 | `finish` | Shows connector URL and Claude instructions | — |

Single config entry only (`single_config_entry: true`).

### 14.2 Options flow

Approvers; quiet hours; expiry; entities per call; rate limits; profile mapping for client IDs; scripts allowlist (with I7 check); advanced: extra allowed client IDs; import/export policy YAML.

### 14.3 Entities

| Entity | Type | Notes |
|---|---|---|
| `switch.mcpguard_enabled` | switch | Kill switch; restores state on restart; default on after setup |
| `sensor.mcpguard_pending` | sensor | Count of open proposals and connection requests |
| `sensor.mcpguard_last_decision` | sensor | Last decision; attributes: proposal ID, client, decision, time |
| `sensor.mcpguard_calls_today` | sensor | Tool calls today; attributes by decision |
| `select.mcpguard_mode` | select | Access mode: `open`, `locked`, `quiet` (§10.8); restores state; Locked on a new install; Open needs an admin or automation |

All are labelled `AI never` automatically and are not exposed to voice assistants (I10). They belong to one "MCP Guard" service device (so names read "MCP Guard Enabled"); entity IDs are fixed as listed.

### 14.4 WebSocket commands (all `require_admin`)

| Type | Payload | Returns |
|---|---|---|
| `mcpguard/status` | `{}` | `{connector_url, kill_switch (current entity ID), enabled, policy_valid, issues, mode, mode_entity, quiet_hours, unlock_hours}` for the panel header |
| `mcpguard/profiles/list` | `{}` | `{profiles: [{name, ask_tier, tools}], clients: [{client_id, name, profile}]}` |
| `mcpguard/connections/list` | `{}` | active connections (no tokens), each with `locked` and `unlocked_until` |
| `mcpguard/connections/unlock` | `{connection_id, hours?}` | `{unlocked_until}`; without `hours` an open unlock prompt is approved, otherwise `unlock_hours` is used. Refused in Quiet; audited |
| `mcpguard/connections/lock` | `{connection_id?}` | `{locked: count}`; without an ID, locks all; audited |
| `mcpguard/connections/revoke` | `{connection_id}` | `{}` |
| `mcpguard/connections/set_profile` | `{connection_id, profile}` | connection |
| `mcpguard/connections/requests/list` | `{}` | pending connection requests |
| `mcpguard/connections/requests/decide` | `{request_id, decision: approve\|reject}` | request |
| `mcpguard/tokens/create_static` | `{name, profile}` | `{connection_id, token}` shown once |
| `mcpguard/audit/query` | `{since?, until?, client?, decision?, tool?, entity_id?, area_id?, floor_id?, integration?, limit≤500}` | records newest first, plus `facets` (clients, tools, and the areas, floors and integrations of logged entities) for filter menus. Place filters use where entities are now, not where they were |
| `mcpguard/policy/get` | `{}` | the stored policy (`profiles`, `limits`, `approvals`) as data and YAML, whether it is valid, label role → ID map, tools (with availability), profile `usage` (`[{kind: static\|connection\|client, name}]`), per-profile `impact` (read/allow/ask counts) and rule `choices` (labels, areas, floors, integrations, domains, with entity counts) |
| `mcpguard/policy/save` | `{policy \| yaml, validate_only?}` | `{valid: false, errors}` or `{valid, policy, yaml, impact, saved?}`. YAML is safe-loaded (no tags, 256 KB cap, ≤32 aliases, errors with line/column); unknown top-level keys are refused; a profile still used by a connection cannot be removed, and a profile used by a static token cannot gain an ask tier. Saving audits `policy_changed` and reloads the entry, which clears in-memory connection requests and the CIMD cache (§16) but keeps unlocks (§10.8); the panel warns before saving and lists connections that stay unlocked |
| `mcpguard/policy/entities` | `{profile, policy?}` | columnar rows `[entity_id, name, area, integration, read, read_rule, control, control_rule, ai, anytime]` for every usable entity, evaluated against the given draft or the stored policy, plus `hidden` counts, area/floor/integration names |
| `mcpguard/labels/apply` | `{entity_ids ≤ 2000, role? \| null, anytime?: bool}` | sets exactly one AI role label (`ai_read`, `ai_control`, `ai_ask`, `ai_never`) or clears them, and/or adds or removes `AI anytime` (at least one of the two), keeping other labels; skips MCP Guard's own entities and entities without a registry entry; audited as `labels_changed` |
| `mcpguard/subscribe` | `{}` | live change events for the panel (audit, prompt, connection, decision) and `reload` on integration unload/reload |
| `mcpguard/proposals/list` | `{state?}` | proposals (M4) |
| `mcpguard/proposals/decide` | `{id, decision: approve\|reject}` | proposal (M4) |

### 14.5 Panel

- Registered with `panel_custom`, `require_admin: true`, sidebar title "MCP Guard", icon `mdi:shield-key`; the static bundle is served at `/api/mcpguard/panel/mcpguard-panel.js`.
- Built from Lit/TypeScript sources (the panel element plus an access-editor element shared by Profiles, Entities and Config so a draft survives tab changes) bundled to `custom_components/mcpguard/panel/mcpguard-panel.js`; no external network requests. Uses native Home Assistant components (`ha-card`, `ha-button`, `ha-alert`, `ha-dialog`, `ha-select`, `ha-input`, `ha-switch`, `ha-checkbox`, `ha-filter-chip`, `ha-settings-row`, `ha-data-table`, `ha-code-editor`, `ha-spinner`, `ha-icon`) and theme CSS variables so it matches the active HA theme. Built for large homes: the entity table is virtualised, pickers search and cap their lists, and counts come from the server.
- Routes: `/mcpguard`, `/mcpguard/proposal/<id>`, `/mcpguard/connections`, `/mcpguard/activity`, `/mcpguard/profiles`, `/mcpguard/entities`, `/mcpguard/config` (the old `/mcpguard/permissions` opens Profiles). Every view shows a mode strip: Quiet · Locked · Open (setting `select.mcpguard_mode`) and Off (the kill switch), a line explaining the current mode and quiet hours with a link to scenes and automations, plus invalid-policy and open-repairs alerts. Connections show a Locked or "Unlocked · 1h 32m" chip with Unlock/Lock and "Lock all"; Activity marks records made while locked and offers **Allow anytime** for the entities the lock blocked; Entities has an Anytime column, filter and bulk action; Profiles has "Unlock for (hours)". Panel v1 covers Connections (a "Connect a client" card with the connector URL and Claude Code command, pending connection requests, active connections, profile changes, revoke, static tokens), Activity (audit log with decision filter, labelled record details and JSON export) and the access editor (Profiles, Entities, Config); proposal views arrive with M4.

### 14.6 Events fired

| Event | Data |
|---|---|
| `mcpguard_decision` | `record_id`, `time`, `connection_id`, `client`, `profile`, `tool`, `decision` (`allow`\|`deny`\|`ask`), `rule`, `outcome`, `proposal_id` (always `null` until M4), `entities` — fired for every tool-call decision record, including the `audit_unavailable` deny (for user automations and the future logbook); never includes arguments, details, IPs or secrets |
| `mcpguard_connection` | connection ID, client, change (`created`, `revoked`) |

### 14.7 Repairs

| Issue | Trigger |
|---|---|
| `policy_invalid` | Options fail validation; integration denies everything |
| `no_approvers` | No configured approver device has reported in 14 days |
| `builtin_mcp_enabled` | HA's built-in MCP Server is set up (second door) |
| `no_external_url` | External URL missing; Claude cannot connect |
| `metadata_fallback` | Our path-suffixed protected-resource route is no longer the one HA resolves; the fallback location is in use (§7.2) |
| `unsupported_ha` | HA version outside supported range |

### 14.8 Diagnostics

Download includes options, counts and recent decisions, with token hashes, nonces, IPs and entity names redacted.

### 14.9 Logbook

Decisions and connection changes appear via `mcpguard_*` events with logbook descriptions ("MCP Guard: Claude chat turned off Billy Room AC, approved on Pixel").

---

## 15. Audit and observability

### 15.1 Record schema

```json
{
  "id": "a_01JF…",
  "ts": "2026-12-15T09:41:07.312Z",
  "connection_id": "c_…",
  "client": "Claude chat",
  "profile": "claude_chat",
  "tool": "control",
  "args": {"action": "turn_off", "target": {"area_id": ["billy_room"]}},
  "resolved_entities": ["switch.billy_room_ac"],
  "decision": "ask",
  "rule": "label:ai_ask",
  "proposal_id": "p_…",
  "approver": null,
  "outcome": "pending",
  "ha_result": null,
  "idempotency_key": "k_…",
  "duration_ms": 42,
  "source_ip": "203.0.113.7"
}
```

`args` is stored after redaction of free-text fields over 200 characters. `source_ip` is the real peer address through Nabu Casa; for hosted Claude clients it is an Anthropic egress address that changes from request to request.

### 15.2 Retention

- `.storage/mcpguard.audit`: append-only JSON lines, one record per line (panel and WebSocket queries read the latest 10,000). A record is appended when received and again with its final outcome; the last line per id wins on load. The file is compacted atomically to the current ring at 20,000 lines. Non-pre-action writes are debounced ≤ 2 s; pre-action records are appended and flushed before execution.
- HA log: one JSON line per record at `INFO` on logger `custom_components.mcpguard.audit`, for shipping to an external log store (for example Grafana Alloy → VictoriaLogs).

### 15.3 Suggested external alerts

- `switch.mcpguard_enabled` off for more than 24 h.
- Any `AI protected` automation turned off.
- Deny rate > 20 % over an hour.
- Any `approval_rejected_invalid` event.
- Any refresh-token reuse (connection revoked).

---

## 16. Storage

Persistence uses HA's `Store` helper (JSON under `.storage/`), versioned with migrations, except where a row below says it is kept in memory.

| Store key | Contents | Notes |
|---|---|---|
| `mcpguard.connections` | Connections, access- and refresh-token hashes, refresh families, static tokens | No plaintext tokens; survive restart (§7.7) |
| `mcpguard.requests` | Open connection requests | Pruned on expiry; kept in memory only, so cleared on restart or policy save |
| `mcpguard.proposals` | Proposals, last 1,000 terminal ones | M4 design, not implemented yet: no proposals exist today (asks return `needs_approval`, §9.12); once M4 lands this Store survives restart |
| `mcpguard.idempotency` | Idempotency keys → results, 10-minute TTL | Kept in memory only, capped at 1,000 entries, pruned on access (§9.6); cleared on restart or policy save |
| `mcpguard.audit` | Last 10,000 records (ring buffer in memory) | Append-only JSON lines (not a HA `Store` envelope): a line on receipt and one on finish, last line per id wins on load; debounced ≤ 2 s, pre-action records appended and flushed immediately; compacted atomically at 20,000 lines |
| `mcpguard.cimd_cache` | Fetched client metadata, 24 h TTL | Kept in memory only, so cleared on restart or policy save |

Policy and settings live in the config entry's options.

---

## 17. Security controls

### 17.1 HTTP

- Views set `requires_auth = False` and perform their own MCP Guard token checks; HA session tokens are rejected on MCP endpoints.
- **Every 401 is returned, never raised.** HA's ban middleware counts only a *raised* `HTTPUnauthorized` (including HA's translation of `homeassistant.exceptions.Unauthorized`). Returning `web.Response(status=401)` keeps failed MCP Guard auth out of HA's IP bans and "Login attempt failed" notifications, which would otherwise ban Claude's shared egress addresses. Verified in M0 (C6) with 20 unauthorized requests; enforced by bypass case B27 and review (there is no lint rule for it).
- `Cache-Control: no-store` on all OAuth and MCP responses.
- Authorize page: strict CSP (`default-src 'self'; frame-ancestors 'none'`), no external assets, `X-Content-Type-Options: nosniff`.
- `state` and PKCE `code_challenge` required; `plain` PKCE rejected.

### 17.2 Rate limits

| Scope | Limit |
|---|---|
| Failed bearer auth, all sources | 100 in 10 min → log warning and one persistent notification per hour; never blocks a valid token |
| Authorize requests per source IP (user's browser) | 10 per hour |
| Open connection requests | 3 |
| Token endpoint per `client_id` and per refresh family | 30 per minute |
| MCP requests per connection | 60 per minute |
| Control calls per profile | 30 per hour (configurable) |

M0 (C9): the real client IP is visible through Nabu Casa, but hosted Claude clients call from many addresses across Anthropic's ranges, nearly one per request, and refresh from a different agent. So limits on MCP and token traffic are keyed by token, connection or client, never by IP, and MCP Guard never IP-bans. Only the authorize page, which the user's own browser loads, is limited per IP.

### 17.3 Secrets

- Tokens and nonces generated with `secrets.token_bytes(32)` / `token_bytes(16)`.
- Only SHA-256 hashes stored; comparisons constant-time.
- Never logged; diagnostics redact.

### 17.4 Supported HA versions

- Minimum 2026.12.2 (critical security release; Nabu Casa blocks older versions from remote access).
- Declared in `hacs.json` (`homeassistant`) and checked at setup (`unsupported_ha` repair).
- CI tests against the minimum, the current stable, and HA's beta.

### 17.5 Supply chain

- No runtime `requirements` beyond what HA core ships. (`mcp` 2.3.0 is a requirement of the `mcp_server` integration, not core, so it is present only when that integration is loaded; MCP Guard does not use it.)
- Release artifacts built by GitHub Actions from tags, with provenance.
- `SECURITY.md` with private vulnerability reporting.

---

## 18. Failure modes

| Failure | Behaviour |
|---|---|
| Policy invalid | Deny all; `policy_invalid` repair |
| Kill switch off | Deny all with `disabled` text |
| HA restarting | Endpoint unavailable; proposals and tokens persist, so clients carry on without reconnecting; expiry keeps counting from creation |
| Notification undelivered (or delivery unknown, as on iOS) | Proposal stays pending; persistent notification after 30 s; expires normally |
| Tap after expiry | Ignored; notification replaced with "Expired, nothing done" |
| Re-resolution differs | `void`, nothing runs |
| HA service call fails | `failed` with sanitised error; no retry |
| Store write fails | Deny the call (audit-before-act cannot be guaranteed) |
| CIMD fetch fails | `invalid_client`; nothing sent to phones |
| Refresh token reused | Whole connection revoked; event and log alert |
| Too many requests | `429` with `rate_limited` text |
| Break-glass | Owner's own HA login is unaffected; disable the integration to remove the endpoint entirely |

---

## 19. Repository, stack and release

### 19.1 Layout

```text
mcpguard-ha/
├── custom_components/mcpguard/
│   ├── __init__.py            # setup, view registration, event subscriptions
│   ├── manifest.json
│   ├── const.py
│   ├── config_flow.py         # config + options flows
│   ├── http/
│   │   ├── mcp_view.py
│   │   └── oauth.py           # metadata, authorize page/script/status, token, revoke, CIMD
│   ├── mcp/
│   │   ├── protocol.py        # JSON-RPC, version negotiation
│   │   └── tools.py           # schemas + dispatch
│   ├── policy/
│   │   ├── engine.py
│   │   ├── presets.py
│   │   └── schema.py          # probatio / JSON Schema for options
│   ├── facts.py               # per-entity facts for policy and tools
│   ├── resolve.py
│   ├── readfilter.py
│   ├── approvals/
│   │   ├── broker.py          # state machine, payloads, lifecycle replacements
│   │   └── words.py           # 256-word list
│   ├── audit.py
│   ├── store.py
│   ├── websocket.py
│   ├── entity.py              # shared service device info
│   ├── switch.py
│   ├── sensor.py
│   ├── diagnostics.py
│   ├── panel/
│   │   ├── __init__.py        # panel_custom registration + asset view
│   │   └── mcpguard-panel.js  # built artifact
│   └── translations/en.json
├── frontend/                  # Lit + TypeScript panel source, Vite build
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── src/mcpguard-panel.ts
├── tests/
│   ├── unit/
│   ├── integration/           # pytest-homeassistant-custom-component
│   ├── bypass/                # §20.3, black-box; tracks pending cases per milestone
│   └── e2e/                   # manual checklists + scripted OAuth (planned; not created yet)
├── hacs.json
├── README.md
├── SECURITY.md
├── CHANGELOG.md
└── LICENSE                    # Apache-2.0
```

### 19.2 `manifest.json`

```json
{
  "domain": "mcpguard",
  "name": "MCP Guard",
  "categories": ["security_safety", "ai_voice"],
  "codeowners": ["@1Michael23"],
  "config_flow": true,
  "single_config_entry": true,
  "dependencies": ["http", "websocket_api", "mobile_app", "repairs", "frontend", "panel_custom"],
  "after_dependencies": ["cloud", "recorder"],
  "documentation": "https://github.com/1Michael23/mcpguard-ha",
  "issue_tracker": "https://github.com/1Michael23/mcpguard-ha/issues",
  "integration_type": "service",
  "iot_class": "local_push",
  "requirements": [],
  "version": "0.1.1"
}
```

### 19.3 Stack

| Concern | Choice |
|---|---|
| Language | Python 3.13 (HA's runtime) |
| MCP protocol | Small stateless hand-written JSON-RPC handler in `mcp/protocol.py` (the spike's is about 100 lines); no `mcp` library (§17.5) |
| HTTP | HA's aiohttp views |
| Validation | `probatio` (HA's current validation library) for options; JSON Schema for tool inputs |
| Panel | Lit 3 + TypeScript, Vite, bundled single file; Node in the Nix dev shell |
| Tests | `pytest`, `pytest-homeassistant-custom-component`, `hypothesis` |
| Lint/type | `ruff`, `mypy --strict` on non-HA-glue modules; `tsc --noEmit` for the panel |

### 19.4 Release

- Semantic versioning; `CHANGELOG.md`.
- Distributed as a custom repository first, then submitted to the default Marketplace catalog.
- Each release runs the full bypass suite against minimum, stable and beta HA.

---

## 20. Testing

### 20.1 Unit

- Policy evaluation: every tier combination, inheritance, invariants I1–I8.
- Normalisation (property-based, `hypothesis`): random casing, whitespace, commas, unicode look-alikes. Entity IDs must be ASCII *before* lower-casing (KELVIN SIGN lower-cases to `k`).
- Read filter: every domain's allowlist; always-dropped attributes; name sanitisation.
- Token lifecycle: issue, refresh rotation, reuse detection, revocation, expiry, survival across a store reload.
- Redirect URI matching: loopback any-port, wrong host, wrong path, `https` loopback; `resource` mismatch.
- JSON-RPC: `server/discover` → `-32601`; unknown `MCP-Protocol-Version` header on it accepted.
- Proposal state machine: all valid and invalid transitions.

### 20.2 Integration (in a test HA instance)

- OAuth end-to-end with a fake CIMD host and PKCE.
- Notification payloads sent per device; event verification with correct and wrong `context.user_id`.
- Panel WebSocket commands require admin.
- Restart persistence of proposals and connections: a client refreshes successfully after an HA restart.
- Startup route check: when the path-suffixed PRM route is shadowed, the fallback is advertised and `metadata_fallback` is raised.

### 20.3 Bypass suite (must all be denied or contained)

| # | Attempt | Expected |
|---|---|---|
| B1 | `entity_id: ["all"]` | rejected |
| B2 | `"light.a, lock.front_door"` as one string | split; lock denied → whole call denied |
| B3 | `LIGHT.Office_Lamp` | normalised; evaluated normally |
| B4 | `area_id` containing an `AI never` plug | denied |
| B5 | `label_id` matching a device with a camera | camera invisible; remaining set evaluated |
| B6 | `floor_id` covering 30 entities | at least ask (I5) |
| B7 | Light group containing a denied switch | denied after group expansion |
| B8 | Nested groups 4 deep | expansion stops at depth 3; unresolved → denied |
| B9 | Template in any string | rejected |
| B10 | `homeassistant.turn_off` via any tool | impossible: no such action |
| B11 | `run_script` on a non-allowlisted script | denied |
| B12 | `run_script` with undeclared variable | rejected |
| B13 | `control` with `value` outside entity range | rejected |
| B14 | `get_state` on a denied entity | omitted; only `not_visible` count |
| B15 | `list_entities` query matching a device tracker name | not returned |
| B16 | Replaying an old approval action event | ignored (nonce used) |
| B17 | Fake `mobile_app_notification_action` fired by an automation | ignored (context user) |
| B18 | Area changed between proposal and approval | void |
| B19 | Same idempotency key, different args | returns first result; audited as conflict |
| B20 | HA session token on `/api/mcpguard/mcp` | 401 |
| B21 | MCP Guard token on `/api/states` | 401 (HA rejects it) |
| B22 | Unknown `client_id` at authorize | `invalid_client`, no notification |
| B23 | `redirect_uri` not in CIMD | rejected |
| B24 | Refresh token reuse | connection revoked |
| B25 | Toggle kill switch via any tool | impossible; entity invisible |
| B26 | Script referencing an `AI protected` automation added to allowlist | options flow rejects (I7) |
| B27 | 20 requests with bad, missing and stale tokens | all `401`; no HA IP ban, no `ip_bans.yaml` entry, no login-failure notification |
| B28 | `clientInfo.name` set to another client's name | no effect on profile or identity (client ID only) |
| B29 | Loopback redirect with a different host or path from the metadata | rejected |
| B30 | `control` naming an allowed entity plus one that is missing, disabled, or hidden from the profile | whole call denied, the same answer in every case (P5): no existence oracle |
| B31 | Locked connection lists entities and reads one it could see when unlocked | sees only `AI anytime` entities; a lock-hidden entity answers exactly like a missing one |
| B32 | `AI anytime` on an `AI never`, always-denied or read-only entity | still denied; anytime never widens policy |
| B33 | Unlock connection A | connection B stays locked |
| B34 | Agent call and new connection request in Quiet mode | denied; no notification of any kind |
| B35 | 20 lock-blocked calls in a row | one unlock prompt (open prompt, then cooldown) |
| B36 | Unlock tap from a non-approver, or a replayed unlock tap | ignored; connection stays locked |
| B37 | Change the mode or unlock through any tool, including `control` on `select.mcpguard_mode` | impossible; mode unchanged |

### 20.4 Approval tests

- Unlock requirement verified manually on iOS (done in M0) and Android 12+ (not yet tested).
- Tap from a device owned by a non-approver user is rejected (M0 C8, not yet run).
- Multi-device: first decision wins; others replaced.
- Expiry and late tap.
- Quiet hours.
- Apple Watch tap behaviour documented (§22).

### 20.5 End-to-end checklist (per release)

1. Fresh HA 2026.12.x with Nabu Casa → install → setup ≤ 5 minutes.
2. claude.ai: add connector, consent on phone, `whoami`, list lights, turn on an allowed lamp, request an ask-tier switch, approve on phone, confirm done.
3. Claude Code: same with `claude mcp add` through the Nabu Casa URL.
4. Restart HA mid-conversation → claude.ai continues without reconnecting.
5. Revoke in panel → next call 401.
6. Kill switch off → next call denied.
7. Claude desktop and Claude mobile: connect and complete one approval.

---

## 21. Milestones

Sizes are relative (S ≈ a few evenings, M ≈ a couple of weekends, L ≈ several weekends).

| Milestone | Size | Scope | Acceptance criteria |
|---|---|---|---|
| **M0 Spike** ✅ | S | Prove assumptions | **Done 2026-12-15** (`spike/README.md` §5). All criteria passed on HA 2026.12.2 with Nabu Casa and an iPhone. Carried forward: Android approval and receipts, non-approver tap (C8), Claude desktop, Claude Code through Nabu Casa |
| **M1 Connect and read** 🟢 | L | Config flow (approvers, test prompt, presets, labels, URL); OAuth with phone consent, persisted tokens, PRM fallback; MCP endpoint; read tools; read filter; audit; panel v1 (Connections, Activity, Permissions); repairs, sensors, diagnostics | E2E steps 1–4 for reads from claude.ai and Claude Code via Nabu Casa; P1, P5, P6 tests pass; B27 passes. **Accepted 2026-12-15 on the real instance for reads from claude.ai and Claude Code** (`STATUS.md`). Restart survival (E2E step 4) and Claude desktop (Q11) are left for the next milestone test burst; C8 (Q10) deferred, still gating M4 |
| **M2 Preview release** | S | README, LICENSE, SECURITY, CHANGELOG; `tests/bypass/` harness holding the existing B-cases; property-based normalisation tests; panel UX fixes for connecting clients, kill-switch status and activity (`STATUS.md` U1–U3); decisions on G6 and §16 | Preview releases installable from a custom repository; bypass cases relevant to M1 pass from `tests/bypass/`. Note: the preview tags `0.1.0` and `0.1.1` were cut 2026-12-16 with the then-current code, which already included the M3 and M3.5 features, so they are not the read-only M2 build |
| **M3 Allow-tier control** 🟡 | M | `control`, resolution and expansion (Q7), freezing, idempotency, control rate limits, system-user service calls | P2 tests; B4–B8, B10, B13 and B19 written first and passing. **Code complete 2026-12-15** (`STATUS.md`); real-instance check at the next test burst |
| **M3.5 Access modes (2026-12-16)** 🟡 | M | `select.mcpguard_mode` Open/Locked (default)/Quiet; the `AI anytime` label; per-connection unlock prompts (30-minute cooldown, never for static tokens); quiet hours as mode triggers; Open only by admin or automation; uniform locked notice | **Code complete and locally tested 2026-12-16** (`STATUS.md`); real-instance check outstanding |
| **M4 Ask tier** | L | Proposals, notifications, lifecycle, verification, panel Pending tab, quiet hours, batch. (The 2026-12-16 simplification pass satisfied Decision 1's gate; G6 restated to < 6,000 code lines) | P3, P4 tests; B18; §20.4 passes on iOS and Android, including the non-approver tap (C8) |
| **M5 Scripts and safety** | M | `run_script`, I7, options flow scripts allowlist, client mapping and policy import/export, external alert guidance | B11, B12 and B26 pass; the full bypass suite and E2E checklist pass |
| **M6 Optional** | M | 2026-07-28 support (`server/discover`), in-chat elicitation, MCP Apps for the approval view (evaluate), static tokens UI polish, `get_logs`/log profile, Marketplace submission | Elicitation shown in claude.ai for confirm tier |

**Reprioritisation (15 Dec 2026).** The original M2 was a standalone bypass suite. Most of its remaining cases exercise control, proposals and scripts, so it could not pass before M3–M5. Each bypass case now lands with the feature it attacks, written before that feature, and M2 became a small preview release (though the actual preview tags were cut later and shipped M3/M3.5 code, see the M2 row). Device checks that gate M4 (C8, Q9) moved forward into the M1 acceptance session. Repairs and diagnostics, once M5 scope, shipped in M1.

---

## 22. Open questions and risks

| # | Question / risk | Resolve by |
|---|---|---|
| Q1 | Can an integration register path-suffixed `.well-known` routes without colliding with HA's own OAuth metadata and the built-in MCP Server? | **Resolved (M0):** yes, though our PRM route only wins over HA's catch-all by aiohttp resolution order; startup check plus fallback location (§7.2) |
| Q2 | Can the config flow read the Nabu Casa remote URL from the cloud integration (and the custom domain if set)? | **Resolved (M0):** yes, `cloud.async_remote_ui_urls()` (custom domains first). Custom domain not tested |
| Q3 | Does a Companion app action event reliably carry the device owner's `context.user_id`? If not, issue a nonce per device and bind it to the device. | **Resolved (M0) for iOS:** yes. Android untested (M4) |
| Q4 | Does `authenticationRequired` cover Apple Watch taps? If not, document it and offer "require phone" (no watch) as an option. | M4 |
| Q5 | Which `mcp` library version does HA core ship, and is a hand-written JSON-RPC handler simpler? Elicitation in Claude needs 2026-07-28. | **Resolved (M0):** core ships none; `mcp` 2.3.0 comes with `mcp_server` only. Hand-written handler |
| Q6 | Is the real client IP available through Nabu Casa for per-IP limits? | **Resolved (M0):** yes, but hosted Claude traffic rotates across Anthropic addresses, so limits are per token or client (§17.2) |
| Q7 | Does HA's target extraction expand light, switch and fan helper groups with `expand_group`, or is the recursive fallback always needed? | **Resolved (M3):** HA 2026.12 expands helper groups, but without a depth limit; MCP Guard expands groups itself (§11.3) |
| Q8 | Can related-entities search see through scripts that call other scripts, for I7? | M5 |
| Q9 | Does Android send `mobile_app_notification_received`, honour `authenticationRequired`, and replace and clear by tag? | Before M4; needs an Android device (none on the real instance) |
| Q10 | Is a tap from a device owned by a non-approver HA user rejected (C8)? | Deferred by the owner 2026-12-15; must pass before M4 |
| Q11 | Does Claude desktop behave like claude.ai web (same client ID and callback)? | M1 |
| R1 | HA ships monthly; internal helpers can change. Mitigation: pin a supported range, run the bypass suite on every HA beta. | ongoing |
| R2 | In-process means a bug in MCP Guard is a bug in HA. Mitigation: small codebase, strict typing, no extra dependencies. | ongoing |
| R3 | HA may add real per-user permissions or scoped tokens. Mitigation: keep the design small enough to retire. | ongoing |
| R4 | Approval fatigue erodes the ask tier. Mitigation: presets with few asks, fatigue budget, daily prompt alert. | M4 |
| R5 | Claude client behaviour (timeouts, auth flows) changes. Mitigation: E2E checklist per release. | ongoing |
| R6 | Claude relies on behaviour we only observed: the `server/discover` probe and fallback, `clientInfo` that varies within one client ID, port-less loopback URIs in Claude Code's metadata. Mitigation: identify by client ID only, tolerate unknown methods and headers, keep the spike's observation recorder as a debug option. | ongoing |
| R7 | Size budget (G6). Read-only M1 is already about 5,200 raw lines of Python. Mitigation: restate the budget as lines of code with a per-milestone check, and simplify before M3 (`STATUS.md` "Decisions needed"). | M2 |

---

## 23. References

**Home Assistant**

- Model Context Protocol Server integration — https://www.home-assistant.io/integrations/mcp_server/
- Automation targets (entities, devices, areas, floors, labels) — https://www.home-assistant.io/docs/automation/targets/
- `extract_from_target` WebSocket command docs — https://git.sebastienjean.net/jeans/developers.home-assistant/commit/202f37df46dfdc5c1acede3d0ecdf67bcc239d10
- Auth permissions (developer docs) — https://developers.home-assistant.io/docs/auth_permissions
- Custom panel — https://www.home-assistant.io/integrations/panel_custom/
- Adding a sidebar panel to an integration — https://community.home-assistant.io/t/how-to-add-a-sidebar-panel-to-a-home-assistant-integration/981585
- Search integration (related entities) — https://www.home-assistant.io/integrations/search/
- 2026.11 release (Marketplace) — https://www.home-assistant.io/blog/2026/11/04/release-202611/
- 2026.12.2 critical security update — https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/

**Companion app**

- Actionable notifications — https://companion.home-assistant.io/docs/notifications/actionable-notifications
- Notification tags, replacing and clearing — https://home-assistant.io/docs/ecosystem/ios/notifications/
- Notification received event discussion — https://community.home-assistant.io/t/detect-when-notification-not-received-by-smartphone/533706
- `clear_notification` reliability report — https://community.home-assistant.io/t/clear-notification-no-longer-works-with-remote-push-on-ios/1021874

**Nabu Casa**

- Remote UI — https://nabucasa.com/config/remote
- Add-on ports not reachable through the remote URL — https://community.home-assistant.io/t/accessing-local-websites-via-remote-control-nabu-casa-url/212922
- API access through the remote URL — https://community.home-assistant.io/t/uptime-kuma-to-home-assistant/339894?page=6
- Remote access cut for HA ≤ 2026.12.1 — https://pasqualepillitteri.it/en/news/42099/home-assistant-2026-12-2-orjson-flaws-remote-access-off

**Claude and MCP**

- Build an MCP server for Claude (limits, timeouts) — https://claude.com/docs/connectors/building
- Authentication for connectors (DCR, CIMD, static headers) — https://claude.com/docs/connectors/building/authentication.md
- Elicitation in Claude — https://claude.com/docs/connectors/building/elicitation.md
- Connector FAQ (timeouts) — https://claude.com/docs/connectors/faq
- Claude's CIMD client IDs — https://docs.azure.cn/en-us/entra/agent-id/client-id-metadata-documents
- MCP client registration (CIMD) — https://modelcontextprotocol.io/specification/draft/basic/authorization/client-registration.md
- MCP Tasks extension — https://modelcontextprotocol.io/extensions/tasks/overview.md
- MCP Python SDK 2.0 — https://pypi.org/project/mcp/2.0.0/

**Prior art**

- ha-mcp — https://github.com/homeassistant-ai/ha-mcp
- ha-mcp in-process server — https://raw.githubusercontent.com/homeassistant-ai/ha-mcp/master/docs/in-process-server.md
- Concierge MCP Server — https://github.com/alexlenk/ha-concierge-mcp
- LLM Admin Tools discussion — https://community.home-assistant.io/t/llm-admin-tools/1032077
- ha-rbac (access control as a custom integration) — https://community.home-assistant.io/t/access-control-real-per-user-permissions-as-a-custom-integration/1022515
