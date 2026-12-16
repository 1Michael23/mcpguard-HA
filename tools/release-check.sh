#!/usr/bin/env bash
# Pre-release gate. Run from the repository root inside the dev shell:
#
#   nix-shell --run 'tools/release-check.sh'
#   nix-shell --run 'tools/release-check.sh v0.1.2'   # also verify the signed tag
#
# It runs every check and rebuilds the panel from source, failing if the committed
# bundle changed (stale or non-reproducible).
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

ruff check custom_components tests tools
ruff format --check custom_components tests tools
mypy custom_components
mypy --strict custom_components/mcpguard
pytest tests -q

bundle="custom_components/mcpguard/panel/mcpguard-panel.js"
before="$(sha256sum "$bundle")"
( cd frontend && npm ci --ignore-scripts && npm run check && npm run build )
after="$(sha256sum "$bundle")"
if [[ "$before" != "$after" ]]; then
  echo "$bundle is stale: rebuild it from frontend/src and commit it" >&2
  exit 1
fi

if (( $# > 0 )); then
  git tag -v "$1"
fi
