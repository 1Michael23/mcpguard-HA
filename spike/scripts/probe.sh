#!/usr/bin/env bash
# External HTTP checks for the MCP Guard M0 spike (C1, C2, C2b, C3, C6, C9, B20).
#
#   BASE=https://<id>.ui.nabu.casa ./probe.sh            # through Nabu Casa
#   BASE=http://127.0.0.1:8123 ./probe.sh                # local dev HA
#   HA_TOKEN=<long-lived admin token> also fetches the report digest at the end.
#
# Read-only apart from 12 deliberately unauthenticated MCP calls (C6).
set -euo pipefail
: "${BASE:?set BASE to the HA origin, e.g. https://xxxx.ui.nabu.casa}"
BASE="${BASE%/}"
pass=0 fail=0
tmp=$(mktemp) hdr=$(mktemp)
trap 'rm -f "$tmp" "$hdr"' EXIT

check() { # name expected_status url [curl args...]
  local name=$1 want=$2 url=$3; shift 3
  local got
  got=$(curl -s -o "$tmp" -w '%{http_code}' "$@" "$url" || echo 000)
  if [[ "$got" == "$want" ]]; then
    printf 'PASS  %-46s %s\n' "$name" "$got"; pass=$((pass + 1))
  else
    printf 'FAIL  %-46s got %s want %s\n' "$name" "$got" "$want"; fail=$((fail + 1))
    head -c 300 "$tmp"; echo
  fi
}

body_has() { # name jq_expr
  if jq -e "$2" "$tmp" >/dev/null 2>&1; then
    printf 'PASS  %-46s\n' "$1"; pass=$((pass + 1))
  else
    printf 'FAIL  %-46s %s\n' "$1" "$(head -c 300 "$tmp")"; fail=$((fail + 1))
  fi
}

echo "== C1 reachability / C9 client IP"
check "probe view reachable" 200 "$BASE/api/mcpguard/spike/probe?label=probe.sh"
cat "$tmp"; echo
echo "   ^ is 'remote' your real public IP (C9)? 127.0.0.1 or a Nabu Casa address means no per-IP limits"

echo "== C2 protected resource metadata (spike must win over HA's catch-all)"
check "PRM .well-known suffixed" 200 "$BASE/.well-known/oauth-protected-resource/api/mcpguard/mcp"
body_has "PRM resource is /api/mcpguard/mcp" '.resource | endswith("/api/mcpguard/mcp")'
body_has "PRM AS is /api/mcpguard (not HA root)" '.authorization_servers[0] | endswith("/api/mcpguard")'
check "PRM fallback path (C2b)" 200 "$BASE/api/mcpguard/oauth-protected-resource"

echo "== C3 authorization server metadata"
check "ASM path-inserted" 200 "$BASE/.well-known/oauth-authorization-server/api/mcpguard"
body_has "ASM advertises CIMD" '.client_id_metadata_document_supported == true'
body_has "ASM issuer ends /api/mcpguard" '.issuer | endswith("/api/mcpguard")'
check "HA root ASM untouched" 200 "$BASE/.well-known/oauth-authorization-server"
body_has "HA root ASM still HA's" '.authorization_endpoint | endswith("/auth/authorize")'

echo "== MCP endpoint without credentials"
check "POST /mcp no token -> 401" 401 "$BASE/api/mcpguard/mcp" -X POST -H 'Content-Type: application/json' --data '{"jsonrpc":"2.0","id":1,"method":"ping"}' -D "$hdr"
grep -i '^www-authenticate' "$hdr" || { echo "FAIL  no WWW-Authenticate header"; fail=$((fail + 1)); }
check "GET /mcp -> 405" 405 "$BASE/api/mcpguard/mcp"

echo "== C6 invalid bearer must not trigger HA ip_ban / failed-login notices"
for i in $(seq 1 12); do
  curl -s -o /dev/null -X POST -H 'Authorization: Bearer mcpg_at_bogus'"$i" -H 'Content-Type: application/json' \
    --data '{"jsonrpc":"2.0","id":1,"method":"ping"}' "$BASE/api/mcpguard/mcp"
done
check "still reachable after 12 bad tokens" 200 "$BASE/api/mcpguard/spike/probe?label=after-bad-tokens"
echo "   -> also confirm by hand: no 'Login attempt failed' persistent notification, no ip_bans.yaml entry"

echo "== B20 HA token is not an MCP Guard token"
if [[ -n "${HA_TOKEN:-}" ]]; then
  check "HA token on /mcp -> 401" 401 "$BASE/api/mcpguard/mcp" -X POST -H "Authorization: Bearer $HA_TOKEN" \
    -H 'Content-Type: application/json' --data '{"jsonrpc":"2.0","id":1,"method":"ping"}'
  echo "== report digest"
  curl -s -H "Authorization: Bearer $HA_TOKEN" "$BASE/api/mcpguard/spike/report" | jq '{facts: .facts | {ha_version, mcp_lib, cloud_remote_ui_url, cloud_remote_ui_urls, route_winners}, digest}'
else
  echo "   skipped (set HA_TOKEN)"
fi

echo "== $pass passed, $fail failed"
[[ $fail -eq 0 ]]
