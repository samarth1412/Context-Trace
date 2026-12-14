# ContextTrace

[![Build](https://github.com/samarth1412/Context-Trace/actions/workflows/ci.yml/badge.svg)](https://github.com/samarth1412/Context-Trace/actions)
[![PyPI](https://img.shields.io/pypi/v/contexttrace.svg)](https://pypi.org/project/contexttrace/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](packages/contexttrace/pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![PyPI Downloads](https://static.pepy.tech/personalized-badge/contexttrace?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/contexttrace)

**Catch evidence your RAG pipeline drops, even when the answer still scores 100%.**

[**Open the live demo**](https://samarth1412.github.io/Context-Trace/demo/) ·
[Product tour](https://samarth1412.github.io/Context-Trace/) ·
[Watch 30 seconds](https://samarth1412.github.io/Context-Trace/assets/demos/atlas-walkthrough.mp4) ·
[Install in CI](docs/ci.md)

ContextTrace is a local Python SDK and CLI for tracing required evidence through
reranking and compression. Review what changed and check the repair in CI.

```bash
python -m pip install --upgrade contexttrace
contexttrace quickstart
```

Open the printed link to review the regression and repair. Run
`contexttrace init --ci` in your repository root to generate a report-only
GitHub workflow, a synthetic baseline and an editable capture script.
Inspect the synthetic files before committing. No API keys are required.

## Explore a regression · 1.6.0

The Atlas assistant still scores 100% on answer support. One clause about
return eligibility disappears during compression. Follow its path in the
dashboard, inspect the text and open the repaired run.

[![A missing answer highlighted in the ContextTrace evidence flow](docs/demo/preview.png)](https://samarth1412.github.io/Context-Trace/demo/)

[Open the offline product tour](docs/index.html) ·
[Read the engineering case study](docs/evidence-case-study.md) ·
[Release notes](release/v1.6.0.md)

The quickstart creates three portable traces and an interactive review. Replay
the printed checks to see the regression exit 1 and the repair exit 0.
Use `contexttrace dashboard --demo --out demo.html` for the full explorer.
Seven synthetic runs cover a lost answer, a removed document, a capture gap,
a paraphrase, a reversed condition, split evidence and a repair. For private
traces, run `contexttrace dashboard baseline.json candidate.json --out review.html`.
The HTML contains original evidence. Share only the redacted JSON export.

The [public formatter replay](benchmarks/real_world_rag/prompt-results.md)
tested 120 controlled comparisons on six saved inputs. All 48 losses also
lowered answer support. The staged check located 32 at an observed step and
reported 16 across a capture gap. [Prepare a separate reviewer kit](docs/dashboard.md#run-an-independent-trial)
to collect voluntary usability feedback.

### Earlier walkthrough

[![Watch the 32-second ContextTrace demo: inspect an answer, check its source, and prevent regressions](docs/assets/demos/contexttrace-poster.png)](https://github.com/user-attachments/assets/304681e1-2e00-45cb-afd0-0c27c6400cce)

**[Watch the 32-second demo](https://github.com/user-attachments/assets/304681e1-2e00-45cb-afd0-0c27c6400cce)**
— Wrong answer → conflicting evidence → corrected answer → regression check.
An illustrated, fictional example using working ContextTrace capabilities.
[Captions](media/contexttrace-demo/captions.vtt) · [Remotion source](media/contexttrace-demo)

```text
query -> retrieved context -> answer claims -> citations -> verdicts -> root cause -> regression test
```

Use it when a RAG or agent score is not enough: ContextTrace points at the
unsupported or contradicted claim, the evidence span and citation involved, why
the failure likely happened, and how to keep it from coming back. It is not a
hosted dashboard. Traces, reports, judge cache, and SQLite state stay local by
default.

See the [1.6.0 guide](docs/quickstart.md) for installation and local tracing.

## Find the step that dropped a condition

The LangChain demo runs the same question through ranking and compression.
The answer stays supported in each case. The check shows where the evidence changed.

| Pipeline change | Requirements retained | Review result |
|---|---:|---|
| Shorten the eligibility FAQ | 3/4 | Block at `compression` |
| Remove the eligibility document | 2/4 | Block at `rerank` |
| Skip ranking capture and lose an answer | 3/4 | Block, source → compression interval |
| Split the question and answer across selected fragments | 4/4 | Pass under unit scope |

```bash
python -m pip install "./packages/contexttrace[langchain]"
python examples/langchain_stages/run.py
```

[Instrument your selector](docs/stage-evidence.md) · [Inspect the 60-pair pilot](benchmarks/stage_evidence/README.md)
· [Run the demo](examples/langchain_stages/run.py)

## Evidence Regression CI

A developer shortens a returns policy to one sentence. The answer still
quotes the 30-day window, but the **unused item** condition disappears.
ContextTrace flags the selection change in the pull request summary.

| Atlas check | Reviewed | [Shortened](examples/evidence_ci/results/regression.md) | [Repaired](examples/evidence_ci/results/fixed.md) | [Capture missing](examples/evidence_ci/results/missing-capture.md) |
|---|---:|---:|---:|---:|
| Answer support | 100% | 100% | 100% | 100% |
| Required evidence retained | 3/3 | 2/3 | 3/3 | Unknown |
| Requirements assessed | 3/3 | 3/3 | 3/3 | 0/3 |
| Decision | Baseline | **Block** | **Pass** | **Block** |

Run the complete offline demo from this checkout.

```bash
python -m pip install ./packages/contexttrace
bash scripts/demo_evidence_ci.sh
```

To try each change yourself, run the fictional app directly. The first
comparison intentionally exits 1. The second runs the repaired selector and exits 0.

```bash
cd examples/evidence_ci
python -I pipeline.py --sentences 1 > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids
python -I pipeline.py --sentences 2 > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids
```

[Install the PR check](docs/ci.md) · [Try the sample app](examples/evidence_ci) ·
[Read the redacted JSON](examples/evidence_ci/results/regression.json) ·
[Release notes](release/v1.4.0.md)

## Privacy and replay fixes · 1.3.1

An answer can keep a perfect support score and
still fail a regression check when a selector drops a required condition.
Diagnosis, QA, repair, comparison and endpoint suites use the same captured
evidence. SDK logging with `log_chunk_text=False` also omits parent text and
linked excerpts stored in lineage metadata.

Try the [offline regression walkthrough](docs/regression-testing.md) with a
source install. See the [patch notes](release/v1.3.1.md) for compatibility.

## What's New In 1.3.0

- Keeps `semantic_v1_calibrated` as the stable default verifier.
- Adds deterministic source-to-selection lineage checks for dropped linked
  evidence, declared material spans, and selected text detached from its source.
- Adds cloning bindings for LangChain `Document` and LlamaIndex nodes while
  preserving IDs, scores, metadata, and existing callback capture paths.
- Adds local `inspect` and `repair` output plus CI gates for observed evidence
  loss and unknown lineage.
- Adds a hash-locked offline acceptance benchmark with separate development and
  held-out cases. The frozen held-out gate passes 10/10 cases with zero missed
  declared losses and zero model or network calls.

See the [1.3.0 release notes](release/v1.3.0.md), the
[evidence-integrity contract](docs/evidence-integrity-v1.3.md), and the
[frozen acceptance benchmark](benchmarks/evidence_integrity/README.md).

## Install

```bash
pip install contexttrace
contexttrace init
```

Install from source for unreleased changes:

```bash
git clone https://github.com/samarth1412/Context-Trace.git
cd Context-Trace
pip install -e packages/contexttrace
```

## Quickstart

```bash
contexttrace verify-demo unsupported_claim --report
contexttrace demo --dataset refund_policy
contexttrace report --last --open
```

Learn the workflow through [six reproducible failure investigations](examples/investigations/README.md),
including stale sources, misleading citations, conflicting runbooks, evidence
gaps, retrieval regressions, and a complete CI debugging walkthrough. Two
[captioned animated demos](docs/assets/demos/README.md) and runnable
[LangChain and LlamaIndex gates](examples/integrations/README.md) use the same
fictional cases and run without a model API.

Default local storage:

```text
.contexttrace/contexttrace.db
```

## Verify A RAG Trace

Create a portable trace with a query, answer, retrieved contexts, and optional citations:

```json
{
  "query": "How long does refund processing take?",
  "answer": "Refunds are processed within 5 business days.",
  "contexts": [
    {
      "id": "policy",
      "text": "Customers may request refunds within 30 days of purchase."
    }
  ]
}
```

Run local evidence checks:

```bash
contexttrace inspect trace.json
contexttrace verify trace.json --report
contexttrace diagnose trace.json --report
contexttrace qa trace.json --corpus docs/ --report
contexttrace repair trace.json --corpus docs/ --out repair_plan.md
```

ContextTrace classifies each claim as `supported`, `partially_supported`, `unsupported`, `unverifiable`, or `contradicted`, then exposes separate statuses for support, truth, source freshness, citation quality, and likely fix.

Important: `supported` means grounded by the selected evidence span. It does not mean independently true, current, or authoritative.

### Audit evidence transformations

Instrument a selector or chunker with captured source lineage, then check
whether it dropped a linked answer, declared qualifier, condition, or value:

```python
from contexttrace import build_evidence_lineage, capture_rag_trace, write_rag_trace

source = "Question: When? Answer: After approval."
lineage = build_evidence_lineage(
    source_unit_id="refund_qa",
    source_text=source,
    linked_parts=[
        {"id": "question", "role": "question", "text": "Question: When?"},
        {"id": "answer", "role": "answer", "text": "Answer: After approval."},
    ],
)
trace = capture_rag_trace(
    query="When?",
    answer="After approval.",
    contexts=[{"id": "selected", "text": "Question: When?", "metadata": lineage}],
)
write_rag_trace(trace, "trace.json")
```

At a framework selection boundary, clone and bind the selected object directly:

```python
from contexttrace import (
    bind_langchain_evidence_lineage,
    bind_llamaindex_evidence_lineage,
)

selected_document = bind_langchain_evidence_lineage(
    selected_document,
    source_document=parent_document,
    material_spans=declared_material_spans,
)
selected_node = bind_llamaindex_evidence_lineage(
    selected_node,
    source_node=parent_node,
    material_spans=declared_material_spans,
)
```

Both helpers preserve the original object and existing callback paths carry the
lineage metadata into ContextTrace.

```bash
contexttrace inspect trace.json --fail-on evidence_integrity
contexttrace repair trace.json --out repair.md
```

The audit runs locally with no model or network calls. Missing lineage stays
unknown, and the stable claim verifier remains unchanged. See the
[evidence-integrity contract](docs/evidence-integrity-v1.3.md) and
[offline examples](examples/evidence_integrity/README.md).

## Diagnose An Agent Trace

`diagnose` also accepts agent step traces and localizes tool/final-answer
failures:

```json
{
  "goal": "Book a meeting with Alex",
  "steps": [
    {
      "type": "tool_call",
      "tool": "calendar.search",
      "args": {"date": "Friday"},
      "result": "No availability"
    },
    {
      "type": "final_answer",
      "content": "I booked it for Friday."
    }
  ]
}
```

```bash
contexttrace diagnose examples/diagnose_agent_trace.json --report --fail-on high_risk
```

The diagnosis flags `tool_result_contradicted_by_final_answer` and suggests
gating final-answer generation on tool-result status.

Turn that diagnosis into a CI regression test:

```bash
contexttrace diagnose examples/diagnose_agent_trace.json \
  --generate-test \
  --test-out tests/contexttrace/test_calendar_agent_diagnosis.py

pytest tests/contexttrace/test_calendar_agent_diagnosis.py
```

## Build A Repair Plan

`repair` turns diagnosis into an evidence-backed implementation plan. With a
local corpus, it distinguishes retrieval miss, reranking failure, chunking
issue, corpus gap, answer overreach, and stale or conflicting evidence:

```bash
contexttrace repair trace.json \
  --corpus docs/ \
  --out repair_plan.md \
  --json-out repair_plan.json
```

The plan records the failed claim, retrieved and corpus evidence, prioritized
root-cause-specific changes, and commands to verify the fix. Add only the
recaptured passing trace to the generated must-pass regression command.

## Local Verification Modes

| Mode | Use When |
| --- | --- |
| `lexical` | Fast default checks with no optional dependencies. |
| `semantic` | Local paraphrase and role-aware contradiction checks. |
| `local_ml` | Offline hash-embedding similarity, optionally backed by a local SentenceTransformers model. |
| `nli` | Local claim+span entailment or contradiction with a local Transformers or ONNX NLI model. |
| `judge` | Higher-accuracy local LLM judging through Ollama, LM Studio, vLLM, or a local OpenAI-compatible server. The judge sees selected evidence spans, not the full answer prose. |

Run the stronger local non-LLM verifier:

```bash
contexttrace verify trace.json --mode local_ml --report
contexttrace verify-benchmark --mode local_ml --case-set all
```

Optional neural local-ML support never downloads models automatically:

```bash
pip install "contexttrace[local-ml]"
set CONTEXTTRACE_LOCAL_ML_MODEL_PATH=C:/models/bge-small-en-v1.5
```

Run local NLI when you want mechanical claim-versus-span entailment:

```bash
pip install "contexttrace[nli]"
set CONTEXTTRACE_NLI_MODEL_PATH=C:/models/deberta-v3-nli
contexttrace verify trace.json --mode nli --report
contexttrace nli-calibrate --case-set all --report
```

Run a local judge with Ollama:

```bash
set CONTEXTTRACE_JUDGE_PROVIDER=ollama
set CONTEXTTRACE_JUDGE_MODEL=llama3.1

contexttrace verify trace.json --mode judge --report
contexttrace judge-calibrate --case-set all --report
```

Remote judges are blocked while `local_only: true` is active. To use a remote judge, explicitly disable local-only mode and configure the provider/API key.

## Diagnose And Regression-Test

```bash
# Find whether support existed elsewhere in the corpus.
contexttrace audit trace.json --corpus docs/ --report

# Compare a baseline and current answer after a prompt, model, or retriever change.
contexttrace compare baseline.json current.json --report

# Turn saved failures into replayable endpoint tests.
contexttrace suite create traces/failure.json --out contexttrace-suite.json
contexttrace suite run contexttrace-suite.json --endpoint http://localhost:8000/query --report
```

Common root causes include `retrieval_miss`, `reranking_failure`, `chunking_issue`, `corpus_gap`, `answer_overreach`, `stale_source`, `citation_mismatch`, and `should_have_abstained`.

`support_status`, `truth_status`, and `source_status` stay separate so a claim can be grounded by a source while the source itself remains stale, wrong, or unassessed.

Source metadata can include `source_authority`, `source_timestamp`, `source_version`, `canonical`, or `canonical_source`. ContextTrace uses those local fields to flag `grounded_but_stale`, `grounded_but_conflicted`, `grounded_by_low_authority_source`, or `supported_by_canonical_source`.

The experimental, opt-in `hybrid_v2` verifier can also infer dated/versioned
source relationships from observable document text when those metadata fields
are absent. It reports the inference basis, distinguishes historical questions
from current operational guidance, preserves unresolved source disagreement,
and marks relevant evidence that lacks the requested fact as `unverifiable`
instead of treating absence as proof. The default `verify_trace` path remains
the frozen `semantic_v1_calibrated` verifier.

```python
from contexttrace.verify import verify_trace_hybrid_v2

result = verify_trace_hybrid_v2(trace, mode="semantic")
```

`hybrid_v2` is an experimental API. In a frozen controlled study it caught more
faults but produced substantially more false alarms and underperformed the stable
default on the balanced release-gate measure. Calibrate it on your target system
before using it as a blocking gate. Its diagnostics do not certify real-world
truth.

## ContextTrace-Bench

ContextTrace-Bench is the repo-level benchmark for claim-level failure attribution,
root-cause diagnosis, citation-error detection, and evidence-span localization.

```bash
python benchmarks/contexttrace_bench/run_contexttrace.py \
  --mode semantic \
  --case-set all \
  --enforce-sota-gates
```

It writes reproducible JSON, Markdown, leaderboard, static HTML, candidate-input,
and error-analysis artifacts to `benchmarks/contexttrace_bench/out/`. The default
run targets 500 cases by adding deterministic generated variants to the curated
real-doc cases. Reports include deterministic 95% case-bootstrap confidence
intervals and per-label breakdowns for the headline verifier metrics.

Run the separate public-doc holdout without generated variants:

```bash
python benchmarks/contexttrace_bench/run_contexttrace.py \
  --mode semantic \
  --case-set public_holdout \
  --no-generated-cases \
  --output-dir benchmarks/contexttrace_bench/out/public_holdout
```

Current 150-case holdout status is tracked in the baseline runbook. The holdout
is kept outside the default 500-case run so it can expose external validation
gaps without invalidating the main leaderboard rows.

`candidate_inputs.jsonl` gives external evaluators the exact trace payloads to
score. Candidate prediction JSON files can then be scored with `--candidate` to
compare ContextTrace against external evaluators or internal baselines on the
same labeled cases. Use `benchmarks/contexttrace_bench/adapt_candidate.py` to
normalize generic evaluator output into the candidate schema.

For external dataset scaffolding, `benchmarks/contexttrace_bench/ragtruth_adapter.py`
builds a ContextTrace-style case pack from RAGTruth `response.jsonl` and
`source_info.jsonl`. Score it with `run_contexttrace.py --case-pack`, and use
`benchmarks/contexttrace_bench/ragtruth_review.py` to generate and apply the
human evidence-span review queue. Treat unreviewed output as review input until
answer-side hallucination spans are manually mapped to source evidence spans.

The public benchmark card is
[`benchmarks/contexttrace_bench/BENCHMARK_CARD.md`](benchmarks/contexttrace_bench/BENCHMARK_CARD.md).
Methodology and baseline runbooks live in
[`benchmarks/contexttrace_bench/METHODOLOGY.md`](benchmarks/contexttrace_bench/METHODOLOGY.md)
and [`benchmarks/contexttrace_bench/BASELINES.md`](benchmarks/contexttrace_bench/BASELINES.md).
The public holdout track is documented in
[`benchmarks/contexttrace_bench/DIAG150.md`](benchmarks/contexttrace_bench/DIAG150.md).
The pinned official CRAG calibration and review track is documented in
[`benchmarks/contexttrace_bench/CRAG.md`](benchmarks/contexttrace_bench/CRAG.md).
Human audit criteria for calling that split frozen are in
[`benchmarks/contexttrace_bench/AUDIT.md`](benchmarks/contexttrace_bench/AUDIT.md).
The evidence and public-claim policy is in
[`docs/sota-readiness.md`](docs/sota-readiness.md).
Run `python benchmarks/contexttrace_bench/sota_gate.py` for the fail-closed,
machine-readable broad-claim gate; the current result is in
[`benchmarks/contexttrace_bench/SOTA_STATUS.md`](benchmarks/contexttrace_bench/SOTA_STATUS.md).
Treat the default 500-case run as verifier-readiness evidence; publish full
competitor rows and independent external dataset results before making broad
broad superiority claims.

## Capture Existing Systems

Capture one live endpoint response:

```bash
contexttrace capture endpoint \
  --endpoint http://localhost:8000/query \
  --query "What is the refund policy?" \
  --answer-path $.answer \
  --contexts-path $.contexts \
  --citations-path $.citations \
  --out traces/refund_trace.json \
  --verify \
  --report
```

Or capture artifacts from Python:

```python
from contexttrace import capture_rag_trace, write_rag_trace

trace = capture_rag_trace(
    query=question,
    answer=answer,
    contexts=retrieved_docs,
    metadata={"system": "support-rag"},
)
write_rag_trace(trace, "trace.json")
```

## SDK Example

```python
from contexttrace import ContextTrace

ct = ContextTrace(project="support-rag")

with ct.trace(query="What is the refund policy?") as trace:
    chunks = retriever.search("What is the refund policy?")
    trace.log_retrieval(chunks)
    trace.log_context(chunks[:5])

    answer = llm.generate("What is the refund policy?", chunks[:5])
    trace.log_answer(answer, usage={"total_tokens": 1200})
    trace.log_citations([
        {"claim": "Refunds are available within 30 days.", "source_chunk_id": "chunk_12"}
    ])

    result = trace.evaluate()
    print(result["failure"]["failure_type"])
```

## Integrations

```bash
pip install "contexttrace[langchain]"
pip install "contexttrace[llamaindex]"
pip install "contexttrace[fastapi]"
pip install "contexttrace[langgraph]"
pip install "contexttrace[otel]"
pip install "contexttrace[all]"
```

Includes LangChain, LlamaIndex, FastAPI, LangGraph, and OpenTelemetry hooks.

## Privacy

ContextTrace makes no network calls unless you point it at an endpoint or configure a judge provider. Local controls include:

- `local_only: true`
- `log_chunk_text: false`
- `log_answer_text: false`
- `storage_path`
- `judge_cache_enabled: true`
- `judge_cache_path: .contexttrace/judge_cache.json`

## Limits

ContextTrace is a diagnostic tool, not a correctness proof. It verifies grounding against provided evidence; it does not certify real-world truth. Claim extraction is rule-based, contradiction detection is conservative, and high-stakes outputs still need human review.

## Links

- PyPI: https://pypi.org/project/contexttrace/
- Latest release: https://github.com/samarth1412/Context-Trace/releases/tag/v1.3.0
- Docs: [docs](docs)
- Artifact schemas: [docs/artifact-schemas.md](docs/artifact-schemas.md)
- Issues: https://github.com/samarth1412/Context-Trace/issues
- Changelog: [CHANGELOG.md](CHANGELOG.md)
