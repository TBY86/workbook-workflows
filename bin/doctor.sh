#!/usr/bin/env bash
# Health check: start every MCP server in mcp/*.json, complete the MCP handshake and list its tools.
# Usage: [WORKBOOK=<workbook repo>] bin/doctor.sh [checkout to run from]
set -uo pipefail
cd "$(dirname "$0")/.."
cwd=${1:-$PWD}
rc=0
for f in mcp/*.json ${WORKBOOK:+"$WORKBOOK"/.archon/mcp/*.json}; do
  echo "== $f"
  out=$(timeout 120 python3 -I bin/mcpProbe.py "$f" "$cwd" 2>&1); echo "$out"
  grep -q ' FAIL' <<<"$out" && rc=1
done
for f in voice/profile.json; do [ -f "$f" ] || { echo "missing $f (run bin/setup.sh)"; rc=1; }; done
exit $rc
