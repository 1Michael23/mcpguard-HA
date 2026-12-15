#!/usr/bin/env bash
# Headless local smoke test for the M0 spike. Runs anywhere `hass` is on PATH
# (packaged as `spike-smoke` by the flake):
#   1. boots HA in a throwaway config dir with the spike installed
#   2. onboards it through the API (no browser) and gets an access token
#   3. runs probe.sh against it
#   4. saves the spike report and HA log to spike/out/, then stops HA
# Exit status is probe.sh's; HA errors mentioning the spike also fail the run.
set -euo pipefail

root="${MCPGUARD_ROOT:-$PWD}"
spike="$root/spike"
[[ -d "$spike/custom_components/mcpguard_spike" ]] || { echo "run from the repo root (or set MCPGUARD_ROOT)"; exit 2; }
port="${PORT:-18123}"
base="http://127.0.0.1:$port"
out="$spike/out"
mkdir -p "$out"
cfg=$(mktemp -d)
hass_pid=""

# shellcheck disable=SC2329  # invoked via trap
cleanup() {
  if [[ -n "$hass_pid" ]] && kill -0 "$hass_pid" 2>/dev/null; then
    kill "$hass_pid" 2>/dev/null || true
    wait "$hass_pid" 2>/dev/null || true
  fi
  rm -rf "$cfg"
}
trap cleanup EXIT

ln -s "$spike/custom_components" "$cfg/custom_components"
sed -e "s/server_port: 8123/server_port: $port/" \
    -e "s#base_url: http://127.0.0.1:8123#base_url: $base#" \
    "$spike/dev-config/configuration.yaml" > "$cfg/configuration.yaml"

echo "== booting HA ($(hass --version)) on $base"
hass --skip-pip --config "$cfg" > "$out/ha.log" 2>&1 &
hass_pid=$!

for _ in $(seq 1 180); do
  if curl -sf -o /dev/null "$base/api/onboarding"; then break; fi
  kill -0 "$hass_pid" 2>/dev/null || { echo "HA exited early"; tail -50 "$out/ha.log"; exit 1; }
  sleep 1
done
curl -sf -o /dev/null "$base/api/onboarding" || { echo "HA did not come up"; tail -50 "$out/ha.log"; exit 1; }

if grep -q "Activating recovery mode" "$out/ha.log"; then
  echo "FAIL  HA is in recovery mode (custom integrations not loaded)"
  grep -E "ERROR" "$out/ha.log" | head -20
  exit 1
fi

echo "== onboarding via API"
client_id="$base/"
auth_code=$(curl -sf -X POST "$base/api/onboarding/users" -H 'Content-Type: application/json' \
  --data "{\"client_id\":\"$client_id\",\"name\":\"Spike\",\"username\":\"spike\",\"password\":\"spike-local-only\",\"language\":\"en\"}" \
  | jq -r .auth_code)
token=$(curl -sf -X POST "$base/auth/token" \
  --data-urlencode grant_type=authorization_code \
  --data-urlencode "code=$auth_code" \
  --data-urlencode "client_id=$client_id" | jq -r .access_token)
[[ -n "$token" && "$token" != null ]] || { echo "onboarding failed"; exit 1; }

# Give the spike's startup-facts task a moment after HA reports started.
sleep 2

echo "== probe.sh"
status=0
BASE="$base" HA_TOKEN="$token" bash "$spike/scripts/probe.sh" || status=$?

curl -sf -H "Authorization: Bearer $token" "$base/api/mcpguard/spike/report" > "$out/report.json" || true
echo "== report saved to $out/report.json"

if grep -E "(ERROR|Traceback).*mcpguard_spike|custom_components/mcpguard_spike" "$out/ha.log" >/dev/null; then
  echo "FAIL  errors from the spike in HA log:"
  grep -nE "ERROR|Traceback" "$out/ha.log" | grep -i -A2 mcpguard | head -40
  status=1
fi
if grep -q "Login attempt or request with invalid authentication" "$out/ha.log"; then
  echo "FAIL  C6: HA logged invalid-authentication attempts:"
  grep "invalid authentication" "$out/ha.log" | head -5
  status=1
fi
echo "== smoke exit $status (HA log: $out/ha.log)"
exit "$status"
