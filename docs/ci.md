# Evidence Regression CI

Use the [offline dashboard](dashboard.md) to review the same decision
locally. In the 1.6.0 development build, `compare --ci --semantic-model PATH`
adds optional bidirectional FAQ review. Strict gates remain the default.
Only `--allow-paraphrases` can turn a qualifying mismatch into a warning.
Use private traces only on trusted machines.

For 1.5.0 development builds, [stage capture](stage-evidence.md) distinguishes
a confirmed source removal from an unobserved step. Pin an action revision
that includes the staged reader when comparing these traces.

Check whether a pipeline change drops a required source span or linked part.
In the [Atlas sample](../examples/evidence_ci), the answer still cites the
30-day return window after the selector loses the unused-item condition.
The [job summary](../examples/evidence_ci/results/regression.md) identifies
the item, stage and source with a concrete repair. These snapshots were
generated locally using the same composite action as the PR workflow.

## Start locally

Install this branch with `python -m pip install ./packages/contexttrace`
or use a 1.4.0 wheel. The comparison runs offline. Start with synthetic
data and a reviewed, passing baseline. Capture the original source, stable
source ID, transformation and required spans or linked parts in
`contexttrace_evidence`. The [working selector](../examples/evidence_ci/pipeline.py)
shows the portable JSON format. Python applications can also call
`build_evidence_lineage`.

```bash
cd examples/evidence_ci
python -I pipeline.py --sentences 1 > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids --report-only
contexttrace compare baseline.json candidate.json --ci --json --report-only
python -I pipeline.py --sentences 2 > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids
```

For private debugging, run `contexttrace repair candidate.json`. The
local repair plan can contain source text. Only the `--ci` projection
is intended for public build logs. It omits query, answer, paths, source
text, excerpts and generated IDs. `--show-ids` opts into public case,
stage, unit, role and required item labels from matched or reviewed
baseline contracts. Use it only after reviewing those labels. Labels must
start with a letter, digit or underscore and contain at most 64 ASCII
letters, digits, dots, hyphens or underscores.

## Install the PR check

1. Commit the reviewed fixture to the application's base branch. Keep
   candidate generation separate. An application change must run the
   current selector and write a fresh candidate.
2. Copy the [pinned workflow](../examples/evidence_ci/.github/workflows/evidence.yml)
   to `.github/workflows/evidence.yml` in the application repository.
   Change the capture command and the two paths for your app. The example
   uses public synthetic identifiers. Remove `show_ids` for private labels.
3. The pinned development commit must exist on GitHub before use. Update
   the pin if it was squash-merged. The comparison action installs the SDK
   from its own revision into an isolated environment. Dependency installation
   needs a Python package index. No model credentials or backend are needed.
4. Start with `report_only: "true"`, review warnings, then remove that input.
   To require success before merging, configure the check in your repository's
   branch rules. A nonzero step exit marks the job failed.

```yaml
- name: Check the current selection
  uses: samarth1412/Context-Trace/.github/actions/contexttrace-rag-eval@c965785d0042ba1935532daf6c7072629e835d8c
  with:
    mode: compare
    baseline_path: baseline.json
    candidate_path: ${{ runner.temp }}/candidate.json
    report_only: "true"
```

The workflow uses `pull_request` with read-only contents access, full Git
history, no persisted checkout credentials and no application secrets.
The comparison reads `baseline_path` with Git at the PR base SHA. A
manual run uses the selected commit. Missing revisions and files are
errors. Editing the working copy of the baseline cannot change the
comparison. Protect the workflow, capture code and baseline through
review. Code in a PR can still misreport what ran. A check cannot attest
to the behavior of untrusted application code.

The [ContextTrace repository workflow](../.github/workflows/evidence-regression.yml)
exercises the bundled action on relevant PRs. When the fixture first lands
it announces a skipped comparison because the base lacks a reviewed copy.
After installation, use manual dispatch to run `fixed`, `regression` or
`missing-capture`. The last two intentionally fail. The external application
workflow always requires the base fixture.

## Policy and outputs

| Result | Exit | Interpretation |
|---|---:|---|
| `pass` | 0 | The selected gates passed and no evidence warning remains. |
| `warn` | 0 | Existing issues, a finding outside the selected gates or a report-only failure. |
| `block` | 1 | At least one enforced comparison gate fired. |
| `error` | 2 | Check the files, trace schema, case identity, policy or action setup. |

The default gates are `any_regression` and `unknown_integrity`. This catches
claim regressions and newly dropped evidence even when answer support
stays constant. Existing evidence losses warn. Use `evidence_integrity` to
block every current loss. Explicit `--fail-on` options replace the CI defaults.
In the action, pass one rule per line in `fail_on`. To limit enforcement to
evidence, use `new_evidence_loss` and `unknown_integrity` together.

The action appends Markdown to the job summary and provides `status`,
`new_losses`, `resolved_losses` and `unknown` as step outputs. It uploads
no report or trace in comparison mode. Use `--ci --json` to consume the
[versioned projection](../examples/evidence_ci/results/regression.json).
`--report-only` keeps policy diagnostics and still fails input errors.

**How to read the counts** · Each mandatory span or linked part in each
reviewed selection contributes one requirement. Coverage is assessed
requirements divided by expected requirements. Retention is the retained
count divided by the same baseline total and is withheld when incomplete.
The [missing-capture example](../examples/evidence_ci/results/missing-capture.md)
has zero assessable items. Revised sources, deleted declarations, ambiguous
siblings and missing stages require review. A source that's entirely absent
cannot be distinguished from a capture gap without a complete stage snapshot.
These checks measure verbatim preservation. A paraphrase or a dropped
condition needs a separate assessment of its effect on answer correctness.

## Endpoint replay

```bash
contexttrace suite create baseline.json --require-integrity --out suite.json
contexttrace suite run suite.json --endpoint http://localhost:8000/query
```

Suite 0.3 requires the stable verifier, complete baseline capture and at
least one required item per case. The embedded baseline owns expectations.
Replaying an existing loss fails this must-pass suite. Explicit extra gates
retain integrity, coverage and error checks. Store the suite privately,
since it includes raw traces. Existing 0.1 and hybrid 0.2 suites keep
their original format. Older readers reject the new verifier profile.

## Dataset and endpoint thresholds

The default `dataset` mode retains the existing score thresholds and
HTML uploads. Use the bundled action for a local benchmark.

```yaml
- uses: ./.github/actions/contexttrace-rag-eval
  with:
    dataset_path: datasets/demo/refund_policy
    fail_on: |
      failure_rate>0.25
      citation_support<0.80
    report_path: .contexttrace/reports/contexttrace-rag-eval.html
```

For endpoint evaluation, supply the URL as well.

```yaml
- uses: ./.github/actions/contexttrace-rag-eval
  with:
    dataset_path: evals/questions.json
    endpoint_url: http://localhost:8000/query
    fail_on: |
      failure_rate>0.25
      unsupported_claim_rate>0.15
```

### Dataset outputs

Dataset mode exposes these outputs.

- `questions_tested`
- `reliability_score`
- `failure_rate`
- `citation_support`
- `unsupported_claim_rate`
- `report_path`

It also uploads the HTML report as an artifact and writes a GitHub markdown summary with pass/fail status.

No hosted dashboard or backend is required.
