# Regression Testing

## Catch evidence loss with an unchanged answer

Use a 1.3.1 or newer source install or wheel. Run this example in an empty directory.
The only difference between the two inputs is the selected text.

```python
from contexttrace import build_evidence_lineage, capture_rag_trace, write_rag_trace

answer = "Atlas accepts returns within 30 days."
condition = "This applies only when the item is unused."
source = f"{answer} {condition}"
metadata = build_evidence_lineage(
    source_unit_id="atlas_returns_policy",
    source_text=source,
    transformation="sentence_selector",
    material_spans=[{"id": "unused", "role": "condition", "text": condition}],
)
for name, selected in [("base", source), ("candidate", answer)]:
    trace = capture_rag_trace(
        query="When are Atlas returns accepted?",
        answer=answer,
        contexts=[{"id": "selected", "text": selected, "metadata": metadata}],
    )
    write_rag_trace(trace, f"{name}.json")
```

```bash
contexttrace inspect candidate.json --fail-on evidence_integrity --fail-on unknown_integrity
contexttrace diagnose candidate.json --fail-on any_issue
contexttrace compare base.json candidate.json --fail-on any_regression
contexttrace repair candidate.json --out repair.md
contexttrace compare candidate.json base.json --fail-on any_regression
```

The first three commands intentionally exit 1. The comparison reports
`material_span_dropped` with unchanged answer support. Repair explains
which condition disappeared. The reverse comparison exits 0 and reports a
resolution. In a real pipeline, regenerate the candidate after fixing the
selector and rerun the original comparison against the same baseline.

| Gate | Behavior |
|---|---|
| `evidence_integrity` | Fail on any current observed integrity issue, including a previously observed one. |
| `unknown_integrity` | Fail when checks lack coverage, including an empty selection. In a comparison, require both inputs to have comparable lineage. |
| `new_evidence_loss` | Fail on a newly observed issue for a matched source and transformation in comparison or replay. |
| `any_regression` | In `compare`, fail on claim regressions, new evidence losses or previously captured requirements that a new raw trace can no longer check. |

To require complete capture as well as passing replay cases, run
`contexttrace suite run suite.json --endpoint http://localhost:8000/query --fail-on any_failure --fail-on unknown_integrity`.
In legacy suites explicit gates replace the default failure and error checks, so include
`any_failure` when adding stricter rules. A must-pass case checks all current
losses even when the baseline was already broken. Keep a reviewed, passing
baseline and preserve lineage in the endpoint response. Automatic replay
checks use the saved trace, including in existing 0.1 and 0.2 suites.

In 1.4.0, create a [required evidence suite](ci.md#endpoint-replay) with
`contexttrace suite create base.json --require-integrity --out suite.json`.
For CI, regenerate a portable candidate from the application and use
`contexttrace compare base.json candidate.json --ci`. See the
[working selector](../examples/evidence_ci) for an end-to-end example.

Files with only claim verdicts can still be compared for claim regressions.
They cannot establish source preservation. Use the explicit unknown gate when
relying on evidence integrity. See the [matching rules](evidence-integrity-v1.3.md)
and [storage guidance](privacy.md) before using private data.

## Experimental source-aware suites

ContextTrace supports an opt-in `hybrid_v2` suite for observable source
supersession and conflict. Create a new suite with the verifier selected:

```bash
contexttrace suite create traces/clean.json \
  --verifier hybrid_v2 --mode semantic \
  --out .contexttrace/suites/source-aware.json

contexttrace suite run .contexttrace/suites/source-aware.json \
  --endpoint http://localhost:8000/query --report
```

The saved suite retains this choice for `suite add` and `suite run`. Hybrid suites
use suite schema `0.2`; their verification results retain the separate hybrid
schema, taxonomy, and identity. Reports identify the experimental verifier.
Use a build that supports schema 0.2 when replaying these suites; older versions
may not understand the saved verifier selection.

Default and existing schema `0.1` suites continue to use
`semantic_v1_calibrated`. Create a new suite to change verifier; changing the
saved identifier alone is rejected when it would mix baseline identities.
Hybrid QA currently accepts supplied trace evidence and does not support the
optional `--corpus` audit. Use the stable suite for corpus audits.

See the [CI debugging walkthrough](../examples/investigations/ci-debugging-walkthrough/README.md)
for a constructed failure and repair using the stable verifier.

Use ContextTrace as a local RAG regression test before merging retrieval, prompt, chunking, or reranking changes.

## Replay Saved RAG Failures

Turn a saved portable trace into a regression case:

```bash
contexttrace suite create traces/refund_failure.json \
  --name refund-suite \
  --out .contexttrace/suites/refund-suite.json
```

Replay the case against your current RAG endpoint:

```bash
contexttrace suite run .contexttrace/suites/refund-suite.json \
  --endpoint http://localhost:8000/query \
  --answer-path $.answer \
  --contexts-path $.contexts \
  --citations-path $.citations \
  --report
```

The suite run exits non-zero when:

- a saved failure still has unsupported or unverifiable claims
- a previously supported case regresses
- citation mismatches appear
- the current answer should have abstained
- the endpoint response cannot be converted into a portable trace

Generate a report from a saved result:

```bash
contexttrace suite report .contexttrace/suites/refund-suite_results.json
```

## Manage Suite Cases

Add new saved failures as they appear:

```bash
contexttrace suite add .contexttrace/suites/refund-suite.json traces/new_failure.json
```

Inspect the suite:

```bash
contexttrace suite list .contexttrace/suites/refund-suite.json
contexttrace suite list .contexttrace/suites/refund-suite.json --json
```

Remove a case directly:

```bash
contexttrace suite remove .contexttrace/suites/refund-suite.json refund_processing_failure
```

Prune cases by status from a saved suite run:

```bash
contexttrace suite prune .contexttrace/suites/refund-suite.json \
  --results .contexttrace/suites/refund-suite_results.json \
  --status passed
```

## GitHub Actions

Use `examples/contexttrace-suite-ci.yml` as a starter workflow. The expected CI loop is:

```text
start local RAG app -> run contexttrace suite -> upload JSON and HTML report
```

## Benchmark A Demo Dataset

```bash
contexttrace benchmark --dataset datasets/demo/refund_policy
```

Outputs:

- `.contexttrace/benchmarks/benchmark_results.json`
- `.contexttrace/benchmarks/benchmark_summary.md`
- `.contexttrace/benchmarks/benchmark_report.html`

## Fail On Thresholds

```bash
contexttrace benchmark \
  --dataset datasets/demo/refund_policy \
  --fail-on "failure_rate>0.25" \
  --fail-on "citation_support<0.80" \
  --fail-on "unsupported_claim_rate>0.15"
```

The command exits non-zero when any threshold fails.

Supported threshold metrics:

- `failure_rate`
- `citation_support`
- `unsupported_claim_rate`
- `retrieval_miss_rate`
- `latency_ms`
- `token_count`
- `cost_usd`
- `reliability_score`

## Evaluate Your Endpoint

```bash
contexttrace eval \
  --dataset evals/questions.json \
  --endpoint http://localhost:8000/query \
  --answer-path $.answer \
  --contexts-path $.contexts \
  --citations-path $.citations \
  --fail-on "failure_rate>0.25"
```

This is useful when your RAG app is already running locally and you do not want to add SDK instrumentation yet.
