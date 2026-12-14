#!/usr/bin/env bash
set -euo pipefail

fail_setup() {
  echo 'status=error' >> "$GITHUB_OUTPUT"
  printf '## ContextTrace · ERROR\n\n%s\n' "$1" | tee -a "$GITHUB_STEP_SUMMARY"
  exit 2
}

[[ "$BASE_SHA" =~ ^[0-9a-f]{40}$ && -n "$BASELINE_PATH" && -n "$CANDIDATE_PATH" ]] ||
  fail_setup 'Set both trace paths and check that the base commit is available.'
[[ -f "$CANDIDATE_PATH" && ! -L "$CANDIDATE_PATH" ]] ||
  fail_setup 'Regenerate the candidate as a regular trace file before running this check.'

scratch=$(mktemp -d "$RUNNER_TEMP/contexttrace.XXXXXXXX")
# Never read a PR's working-tree copy of its own expected requirements.
git --no-replace-objects cat-file blob "$BASE_SHA:$BASELINE_PATH" > "$scratch/base.json" 2>/dev/null ||
  fail_setup 'Missing reviewed baseline. Check the repository-relative path and fetch the base commit with fetch-depth 0.'

options=(--ci)
case "$REPORT_ONLY" in
  true) options+=(--report-only) ;;
  false) ;;
  *) fail_setup 'report_only must be true or false.' ;;
esac
case "$SHOW_IDS" in
  true) options+=(--show-ids) ;;
  false) ;;
  *) fail_setup 'show_ids must be true or false.' ;;
esac
while IFS= read -r rule; do
  if [[ -n "$rule" ]]; then
    options+=("--fail-on=$rule")
  fi
done <<< "$FAIL_ON"

# A cross-repository action pin also pins the verifier source. Keep it
# separate from the application's environment, imports and entry points.
sdk="$GITHUB_ACTION_PATH/../../../packages/contexttrace"
python -I -m venv "$scratch/venv" ||
  fail_setup 'Could not create an isolated Python environment.'
python_bin="$scratch/venv/bin/python"
"$python_bin" -I -m pip --isolated install --disable-pip-version-check -q "$sdk" ||
  fail_setup 'Could not install ContextTrace from the action revision.'
"$python_bin" -I -c 'from contexttrace.cli import main; raise SystemExit(main())' \
  compare "${options[@]}" -- "$scratch/base.json" "$CANDIDATE_PATH"
