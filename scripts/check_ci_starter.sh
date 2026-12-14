#!/usr/bin/env bash
# Run against an installed wheel from a separate consumer directory.
set -euo pipefail

root=$(git rev-parse --show-toplevel)
scratch=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/contexttrace-consumer.XXXXXXXX")
mkdir "$scratch/consumer" "$scratch/action"
cd "$scratch/consumer"
contexttrace init --ci

# Resolve the revision the user actually gets, including the SDK installed by compare.sh.
pin=$(sed -n 's|^ *uses: samarth1412/Context-Trace/.github/actions/contexttrace-rag-eval@||p' .github/workflows/contexttrace.yml)
[[ "$pin" =~ ^[0-9a-f]{40}$ ]]
git -C "$root" archive "$pin" .github/actions/contexttrace-rag-eval packages/contexttrace | tar -x -C "$scratch/action"

export RUNNER_TEMP="$scratch"
export GITHUB_ACTION_PATH="$scratch/action/.github/actions/contexttrace-rag-eval"
export BASELINE_PATH=evals/contexttrace/baseline.json
export CANDIDATE_PATH="$scratch/candidate.json"
export REPORT_ONLY=true SHOW_IDS=false FAIL_ON=""
export GITHUB_STEP_SUMMARY="$scratch/summary.md" GITHUB_OUTPUT="$scratch/outputs"
# write-tree gives the action a reviewed snapshot without creating commits in CI.
git init -q
git add "$BASELINE_PATH"
BASE_SHA=$(git write-tree)
export BASE_SHA
echo '{}' > "$BASELINE_PATH"

check_capture() {
  local expected=$1 losses=$2
  shift 2
  python -I evals/contexttrace/capture.py --out "$CANDIDATE_PATH" "$@"
  : > "$GITHUB_STEP_SUMMARY"
  : > "$GITHUB_OUTPUT"
  bash "$GITHUB_ACTION_PATH/compare.sh"
  grep -Fxq "status=$expected" "$GITHUB_OUTPUT"
  grep -Fxq "new_losses=$losses" "$GITHUB_OUTPUT"
  grep -Fxq 'unknown=false' "$GITHUB_OUTPUT"
  grep -Fq 'Requirements assessed | 4/4 | 4/4' "$GITHUB_STEP_SUMMARY"
  if grep -Fq 'The item must be unused.' "$GITHUB_STEP_SUMMARY"; then
    exit 1
  fi
}

check_capture warn 1 --truncate
grep -Fq linked_part_dropped "$GITHUB_STEP_SUMMARY"
check_capture pass 0
echo "Both staged comparisons passed against $pin."
