# mcpguard-ha — M0 spike

A **throwaway** Home Assistant custom integration (`mcpguard_spike`) that tests every assumption the plan (`../mcpguard-ha-plan.md`) needs to be true before M1 starts. It serves the **real planned paths** (`/api/mcpguard/*` and the suffixed `.well-known` routes), runs a minimal but real OAuth 2.1 + PKCE flow with phone consent, a three-tool MCP endpoint, and a Companion app approval round trip. It **records** everything it sees.

It is not a prototype of the product. No policy, no HA entities, no persistence of tokens, no config flow. Delete it before installing the real integration: it owns the same URLs.

## 1. What is blocking

M0 acceptance criteria from plan §21, the open questions from §22, and four more blockers found while reading HA core (marked ★):

| # | Check | Plan ref | How it's tested | Pass | If it fails |
|---|---|---|---|---|---|
| C1 | `/api/mcpguard/*` reachable through Nabu Casa | §1, M0 | `probe.sh` with the Nabu Casa URL; `is_cloud_request=true` in report | 200 from probe view via remote URL | Project premise fails; reconsider App + custom domain |
| C2 ★ | `/.well-known/oauth-protected-resource/api/mcpguard/mcp` is served by **us**, not HA's catch-all | Q1, §7.2 | `probe.sh`; `facts.route_winners` (in-process aiohttp resolve) | Body has `authorization_servers: [.../api/mcpguard]` | Use C2b permanently |
| C2b ★ | `resource_metadata` outside `.well-known` works with Claude | §7.3 | `metadata_mode: fallback`, reconnect claude.ai | OAuth completes; report shows `metadata.prm` on `/api/mcpguard/oauth-protected-resource` | Both fail → blocker: no way to advertise our AS |
| C3 | `/.well-known/oauth-authorization-server/api/mcpguard` free; HA's root AS metadata untouched | Q1 | `probe.sh` | Both 200, each with its own endpoints | Serve RFC 8414 at an OIDC-style location (recorded probes show which ones Claude tries) |
| C4 | claude.ai completes **CIMD** OAuth against the stub (web + desktop) | G1, §7.4 | Add custom connector → approve on phone → `spike_echo` | `oauth.token_issued` for `https://claude.ai/oauth/mcp-oauth-client-metadata`, no `oauth.dcr_attempt`, `mcp.initialize` recorded | Set `enable_dcr: true`, retest; if only DCR works, plan §7.4 changes (DCR with a strict allowlist on `client_name` and redirect URIs) |
| C4a | HA can fetch Claude's CIMD document (CDN/bot protection) | §7.4 | `oauth.cimd_fetched` vs `oauth.cimd_failed` | Document fetched, `client_id` matches, redirect URI listed | Pin known redirect URIs per client ID instead of fetching |
| C4b | Claude refreshes tokens; reconnects after HA restart (tokens lost) | §7.7 | `access_token_ttl: 120`, keep chatting; then restart HA | `oauth.token_issued via=refresh_token`; after restart, Claude re-runs OAuth or shows reconnect | Document behaviour; refresh TTL tuning |
| C5 | Claude Code completes the same flow (loopback redirect) | G1 | `claude mcp add --transport http mcpguard-spike <url>/api/mcpguard/mcp` | Token issued for the Claude Code client ID; record the *actual* client ID | Update allowlist from observation |
| C6 ★ | Our 401s never feed HA's IP ban or "Login attempt failed" notifications | §17.1 | `probe.sh` sends 12 bad tokens; dev config uses `login_attempts_threshold: 5` | Still 200 afterwards; no notification; no `ip_bans.yaml` entry | Critical: Claude's shared egress IPs would get banned. Must return, never raise, 401 |
| C7 | Actionable notification with `authenticationRequired` round-trips; event's `context.user_id` is the device owner | Q3, §13.5–13.6 | `mcpguard_spike.send_test_prompt`, tap on locked and unlocked phone (iOS and Android) | `event.action` with all four checks true; locked tap demands unlock | Per-device nonces bound to device (plan Q3 fallback) |
| C7a | Delivery receipts, replacement by tag, `clear_notification` | §13.7 | Same; watch the phone after deciding | `event.received` seen (record per OS); notification replaced, then cleared | Drop `delivered` state on platforms without receipts |
| C8 | A tap from a non-approver's device is rejected | §13.6, B17 | `approver_user_ids: [<you>]` plus a device owned by another user in `approver_devices`; tap there | Check `3_context_user_is_approver` false; prompt stays open | Blocker for P3 |
| C9 | Real client IP visible through Nabu Casa | Q6, §17.2 | `probe.sh` and every recorded request | `remote` equals the caller's public IP | Per-IP limits become global limits (plan already allows this) |
| C10 | Remote URL readable from the cloud integration, custom domain first | Q2 | `facts.cloud_remote_ui_url(s)`, `get_url_*` | Correct `https://<id>.ui.nabu.casa` (and custom domain) | Ask the user for the URL in the config flow |
| C11 | Which `mcp` library is installed (if any) | Q5 | `facts.mcp_lib`, `mcp_lib_importable` | Recorded | Already designed around a hand-written handler (desk finding 6) |
| C12 | Claude in the mobile app can complete consent when the authorize page and the approval prompt are on the **same phone** | §6.1 | Connect from Claude mobile | Approve in notification, return to in-app browser, page redirects | Show "approve in the HA app" fallback; consider the panel fallback first on mobile |
| C13 | Browser binding cookie survives Claude's popup / in-app browser | §7.6 | `oauth.status_first_poll` has `bound: true` | `bound: true` on web, desktop, mobile | Bind with a one-time token in the page URL instead of a cookie |
| C14 | `pending` + long-poll UX works in claude.ai | §13.9 | Ask Claude to "run spike_ask then wait" | Claude tells the user to check the phone and loops `spike_wait` until approved | Rework the tool texts; consider elicitation (M6) |

## 2. Desk findings (from HA core source, `dev` branch 2027.1.0.dev0)

Verify each against the real instance (2026.12.x); the spike reports what it actually sees.

1. **HA already owns the protected-resource namespace.** `auth/login_flow.py` registers `/.well-known/oauth-protected-resource` and `/.well-known/oauth-protected-resource/{resource_path:.+}`. For a path whose view does not require HA auth (ours) it returns **404**; for HA-auth paths it advertises HA's own AS. Our exact route should win because aiohttp resolves by longest path prefix first, but that is an aiohttp implementation detail → C2, with fallback C2b, which RFC 9728 permits (the `WWW-Authenticate` header carries the metadata URL).
2. **HA's own AS metadata advertises `client_id_metadata_document_supported: true`** at the exact `/.well-known/oauth-authorization-server`. No collision with the path-inserted `/api/mcpguard` variant, but a client that ignores path insertion would land on HA's login. The spike records any root-level discovery hits from Claude → C3/C4.
3. **HA's `requires_auth` views emit `WWW-Authenticate` pointing at HA's metadata.** Irrelevant for us provided every MCP Guard view is `requires_auth = False`.
4. **Bans come only from a *raised* `HTTPUnauthorized`** (`http/ban.py` `ban_middleware`), including HA translating `homeassistant.exceptions.Unauthorized`. Returning a `web.Response(status=401)` is not counted. This becomes a hard coding rule for M1 (C6).
5. **`mobile_app` fires `fire_event` webhooks with `Context(user_id=<user who registered the app>)`.** So Q3 is likely yes. Two consequences for the plan:
   - the approver is an **HA user**, not a device: any phone logged in as that user can approve;
   - an admin firing the same event from Developer Tools or the WebSocket API also carries their own `user_id`, so the check cannot tell a tap from an admin's event. Admins are out of scope (§4.3), but it should be written down.
6. **`mcp==2.3.0` is a requirement of the `mcp_server` integration, not core.** It's only guaranteed when `mcp_server` is loaded, and plan §17.5 forbids extra requirements, so the hand-written JSON-RPC handler is the default. The spike uses one (≈100 lines).
7. **`cloud.async_remote_ui_urls()` exists** and lists custom domains first, then the instance domain. Q2 is likely yes → C10.
8. **For cloud requests HA's forwarded middleware ignores `X-Forwarded-For`** (`remote.is_cloud_request`). The client IP is whatever the remote tunnel exposes as the peer → C9.

## 3. What the spike contains

```text
spike/
├── custom_components/mcpguard_spike/
│   ├── __init__.py   YAML config, services, startup facts (Q1/Q2/Q5, in-process route resolution)
│   ├── views.py      PRM (+fallback), AS metadata, other-discovery recorder, MCP endpoint, probe, report
│   ├── oauth.py      authorize page + status polling, token (code/refresh with rotation + reuse detection), revoke, DCR recorder
│   ├── prompts.py    actionable notifications, event capture, §13.6 checks, replace/clear lifecycle
│   ├── data.py       in-memory clients, requests, tokens (hashed)
│   ├── obs.py        observation ring buffer (HA Store), request facts with secrets redacted
│   └── words.py      two-word codes
├── scripts/probe.sh  external HTTP checks (C1, C2, C2b, C3, C6, C9, B20)
└── dev-config/       local HA config used by `nix run .#ha-spike`
```

MCP tools: `spike_echo` (connectivity + what the server saw), `spike_ask` (sends a phone prompt, returns `pending`), `spike_wait` (long-poll ≤ 20 s).

Admin-only HA services: `mcpguard_spike.send_test_prompt`, `mcpguard_spike.decide` (panel-approval stand-in), `mcpguard_spike.clear_observations`.

Report: `GET /api/mcpguard/spike/report` with an HA admin token → `facts`, a per-check `digest`, counts, prompts and every observation.

Secrets: tokens, nonces and cookies are stored as SHA-256 only, and appear in observations as `h:<10 hex>`. `Authorization` and `Cookie` headers are redacted. Tokens live in memory only.

## 4. Procedure

### 4.1 Local (no phone, no Nabu Casa), about 15 minutes

```sh
nix-shell                        # SHA-256 repo: nix develop cannot read it yet
ha-spike                         # HA on :8123 with spike/dev-config
# finish onboarding in the browser, create a long-lived token
BASE=http://127.0.0.1:8123 HA_TOKEN=… spike/scripts/probe.sh
```

This gives C2, C3, C6 and C11 locally, plus `facts.route_winners`. Then run the OAuth stub end to end with Claude Code against localhost (`claude mcp add --transport http spike http://127.0.0.1:8123/api/mcpguard/mcp`), approving with `mcpguard_spike.decide`. This exercises the stub's mechanics before anything goes near the real instance.

### 4.2 Real instance (HA ≥ 2026.12.2, Nabu Casa, Companion app on iOS and Android)

1. Copy `custom_components/mcpguard_spike` to `/config/custom_components/`. Add to `configuration.yaml`:
   ```yaml
   mcpguard_spike:
     approver_devices: ["<iPhone device name>", "<Android device name>"]
     access_token_ttl: 120
   ```
   Restart.
2. `BASE=https://<id>.ui.nabu.casa HA_TOKEN=… ./probe.sh` → C1, C2, C3, C6, C9, C10, C11.
3. `mcpguard_spike.send_test_prompt`: tap Approve with the phone **locked**, then unlocked; repeat with Reject; repeat on the second OS; let one expire → C7, C7a.
4. C8: set `approver_user_ids` to your user only, add a device owned by a second HA user, send a prompt, tap on that device.
5. claude.ai web: Settings → Connectors → Add custom connector → `https://<id>.ui.nabu.casa/api/mcpguard/mcp` → Connect → compare codes → approve → ask Claude to call `spike_echo`, then `spike_ask` and wait → C4, C4a, C13, C14. Keep chatting past 2 minutes → C4b refresh.
6. Claude desktop and Claude mobile (C12, same phone).
7. Claude Code → C5.
8. Restart HA mid-conversation → C4b reconnect behaviour.
9. `metadata_mode: fallback`, restart, remove and re-add the connector → C2b.
10. Save the report: `curl -H "Authorization: Bearer $HA_TOKEN" $BASE/api/mcpguard/spike/report > m0-report.json`, and fill §5.

### 4.3 Teardown

Remove the YAML block and `custom_components/mcpguard_spike`, delete `.storage/mcpguard_spike.observations`, remove the connectors in Claude, restart.

## 5. Results

Real instance: HA 2026.12.2 (HA OS), Nabu Casa, one iPhone (iOS Companion app), 2026-12-15. Local runs: HA 2026.12.1 in the nix dev shell. Raw reports are in `spike/out/` (gitignored: they contain the instance URL and IPs).

| # | Result | Evidence (report key / note) | Plan change |
|---|---|---|---|
| C1 | Pass | Real instance 2026.12.2: 67 requests with `is_cloud_request=true` (probe, claude.ai web + iOS app) | None |
| C2 | Pass | Path-suffixed PRM served by the spike through Nabu Casa (`served_by: mcpguard_spike`); in-process `route_winners` agrees; Claude Code and claude.ai both fetch it first | None |
| C2b | Pass | `metadata_mode: fallback`: claude.ai followed `resource_metadata` in `WWW-Authenticate` to `/api/mcpguard/oauth-protected-resource`, then AS metadata, and completed OAuth | Keep as documented fallback if core ever claims the path |
| C3 | Pass | Both clients fetch `/.well-known/oauth-authorization-server/api/mcpguard` right after PRM; no root-level or OIDC probes; HA root AS metadata untouched | None |
| C4 | Pass (web + iOS app) | `oauth.token_issued` for `https://claude.ai/oauth/mcp-oauth-client-metadata`, PKCE S256, `resource` sent at authorize and token, 0 DCR attempts. claude.ai connects twice: `Anthropic/Toolbox` (setup/listing) and `Anthropic/ClaudeAI` (chat; advertises elicitation form+url, `io.modelcontextprotocol/ui` MCP Apps, `.../skills`). Chat runtime sometimes initializes as `claude-code 2.1.348-ccs…` under the claude.ai client ID. Every connection probes `server/discover` (`MCP-Protocol-Version: 2026-07-28`) first, falls back to `initialize` 2025-11-25 on -32601. Desktop app not tested | §7.4 confirmed (CIMD only). Identify clients by OAuth client ID only, never `clientInfo`. §8.2/8.3: answer `server/discover` with -32601 until 2026-07-28 is designed for. M6: elicitation and MCP Apps available in claude.ai |
| C4a | Pass | HA fetched both CIMD docs (200, JSON, ~330 B), no bot protection. Claude chat CIMD also lists grant `urn:ietf:params:oauth:grant-type:jwt-bearer` | §7.4: ignore jwt-bearer (unsupported) |
| C4b | Refresh pass; restart = manual reconnect | Refresh with rotation works (same family, `resource` sent) for claude.ai and Claude Code. After HA restart: claude.ai refresh → `invalid_grant`, retries without token, rediscovers, then the user must click reconnect and approve again | §7.7: persist (hashed) refresh tokens in `.storage` so restarts do not log every client out |
| C5 | Pass (local only) | client_id `https://claude.ai/oauth/claude-code-client-metadata`; redirect `http://localhost:<port>/callback` while CIMD lists port-less loopback URIs; sends `resource`, `scope=mcp`, S256, `state`; no DCR; elicitation form+url advertised. Not re-run through Nabu Casa | §7.5: RFC 8252 any-port loopback match is required |
| C6 | Pass | 20 unauthorized MCP requests (bad, missing and stale tokens, incl. claude.ai after restart): no `http.ban` log line, no notification. Pre-existing ban-log lines on the instance were another client hitting core `/api/mcp` | None; keep return-not-raise rule |
| C7 | Pass (iOS only) | Approve and reject round-trip with all four checks true; `context.user_id` = device owner; locked phone demanded Face ID before the action ran. No Android device available | Android untested |
| C7a | Partial | Replace then clear works for approve, reject, expiry and connect prompts. iOS sent no `mobile_app_notification_received` events (`delivered_to` always empty) | Drop `delivered` state on iOS (plan fallback) |
| C8 | Not run | No device owned by a second HA user available | Retest before P3 |
| C9 | Pass, with caveat | Through Nabu Casa `remote` is the real client IP (checked against an external IP echo). claude.ai requests arrive from many addresses across one Anthropic /24, nearly one per request; token refresh from a different agent (`python-httpx`) | §17.2: rate-limit per token/client, not per IP; never IP-ban |
| C10 | Pass | `cloud.async_remote_ui_url(s)` returned the instance URL (no custom domain configured); `get_url(prefer_cloud)` agrees | None |
| C11 | `mcp` 2.3.0 present because `mcp_server` is loaded | `facts.mcp_lib`, `mcp_server_loaded: true` on the real instance | None: keep hand-written handler (plan §17.5) |
| C12 | Pass | Claude iOS app: approve in the notification on the same phone, switch back, Claude continued on its own | None |
| C13 | Pass (web popup, iOS app, localhost) | `oauth.status_first_poll` `cookie_present: true, bound: true` every time | None |
| C14 | Pass | claude.ai web and iOS app: Claude told the user to check the phone and looped `spike_wait` (20 s timeouts) until decided; with service approval it flagged `decided_via: service` | Keep `decided_via` in wait results |

## 6. Known shortcuts (intentional)

- YAML config, no config flow, no panel. Approvals fall back to an admin service.
- Tokens in memory: an HA restart logs every client out, and that is itself test C4b.
- `allow_any_client: false` by default. If Claude Code turns out to use a different client ID, the attempt is recorded (`oauth.authorize_rejected`) and the allowlist updated.
- The redirect-URI shape check (§7.5) is recorded, not enforced, so the real shapes can be learned.
- No rate limits, no policy, no audit-before-act: those are M1+ concerns that don't block the decision to proceed.
