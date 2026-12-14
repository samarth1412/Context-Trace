#!/usr/bin/env bash
# Run the real selector three times. An unexpected pass is also a failure.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root/examples/evidence_ci"
if [[ -x "$root/.venv/bin/contexttrace" ]]; then
  export PATH="$root/.venv/bin:$PATH"
fi
candidate=$(mktemp)
trap 'rm -f "$candidate"' EXIT

run_selection() {
  local expected=$1 actual=0
  shift
  python -I pipeline.py "$@" > "$candidate"
  contexttrace compare baseline.json "$candidate" --ci --show-ids || actual=$?
  if [[ "$actual" != "$expected" ]]; then
    echo "Expected exit $expected, received $actual." >&2
    exit 1
  fi
}

run_selection 1 --sentences 1
run_selection 0 --sentences 2
run_selection 1 --without-lineage
echo 'All three selections produced the expected decisions.'
