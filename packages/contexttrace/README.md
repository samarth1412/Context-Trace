# ContextTrace

**Catch evidence your RAG pipeline drops, even when the answer still scores 100%.**

ContextTrace is a Python SDK and CLI for tracing a failed answer from the user
query through retrieved context, answer claims, citations, verdicts, root cause,
repair guidance, and CI regression tests.

```text
query -> retrieved context -> answer claims -> citations -> verdicts -> root cause -> regression test
```

Use it when a RAG or agent score is not enough: ContextTrace points at the
unsupported or contradicted claim, the evidence span and citation involved, why
the failure likely happened, and how to keep it from coming back. It is not a
hosted dashboard. Traces, reports, judge cache, and SQLite state stay local by
default.

## Try ContextTrace 1.6.0

[Open the live demo](https://samarth1412.github.io/Context-Trace/demo/) ·
[Watch the 30-second tour](https://samarth1412.github.io/Context-Trace/assets/demos/atlas-walkthrough.mp4)

In a fresh Python environment, run

```bash
python -m pip install --upgrade contexttrace
contexttrace quickstart
```

Open the printed file link to compare the blocked run with its repair.
The command writes three portable traces and a dashboard under
`.contexttrace/quickstart/`. Repeat it safely or choose `--out DIR`.
No API key, model download or framework is required.

## Add a GitHub check

In your repository root, run `contexttrace init --ci`. Review the generated
`evals/contexttrace/capture.py`, synthetic `baseline.json` beside it and
`.github/workflows/contexttrace.yml`. The check starts in report-only mode.
When a PR introduces the baseline, the workflow waits for it to merge
before comparing against it. Run the workflow manually after that merge.
Use sanitized fixtures and keep private traces out of version control.

[Connect your selectors](https://github.com/samarth1412/Context-Trace/blob/main/docs/ci.md)

## Interactive comparison

Open a self-contained dashboard in your browser. Select a path to see
the reviewed source, the selected text and the first observed loss.

```bash
contexttrace dashboard --demo --out demo.html
contexttrace dashboard baseline.json candidate.json fixed.json --out review.html
```

The bundled example works offline without keys or model weights. A report
generated from your own traces embeds private source and answer text. Use
**Export JSON** for a redacted comparison.

To review isolated FAQ rewrites with the pinned local model, add
`--semantic-model PATH` to `compare --ci`. The default gate stays strict.
`--allow-paraphrases` can downgrade a likely equivalent rewrite to a
warning. See the repository's dashboard guide for eligibility and limitations.

## Stage capture

Use the `langchain` extra for the [two-stage example](https://github.com/samarth1412/Context-Trace/blob/main/examples/langchain_stages/run.py).
Start with full LangChain documents carrying stable IDs. Bind the required
fields from your own structured FAQ rows, then run your synchronous selectors.

```python
from contexttrace import LangChainEvidence, bind_langchain_qa

sources = [bind_langchain_qa(doc, question=q, answer=a) for doc, q, a in rows]
run = LangChainEvidence(sources, scope="unit")
run.select("rerank", ranker)
selected = run.select("compression", compressor)
trace = run.trace(query=query, answer=generate(selected))
```

Use one recorder per request. Keep `contexttrace_parent` on derived
fragments and give each selected document a unique ID. Only the final
selection is passed to the answer verifier. A portable trace contains
source and intermediate text, so treat it as private. Use `compare --ci`
for a redacted summary.

## Evidence regression CI

Capture a reviewed
trace with required source spans or linked parts. Regenerate the candidate
with the same question after changing your selector.

```bash
contexttrace compare baseline.json candidate.json --ci
contexttrace compare baseline.json candidate.json --ci --json --report-only
contexttrace suite create baseline.json --require-integrity --out suite.json
```

The check reports answer support, retained requirements and coverage
separately. New losses, answer regressions and incomplete coverage block
by default. The redacted comparison omits trace text and identifiers.
Use `--show-ids` only with reviewed public labels. The suite contains the
original trace and should stay private.

The [Atlas example](https://github.com/samarth1412/Context-Trace/tree/main/examples/evidence_ci)
shows a change from 3/3 to 2/3 retained conditions with unchanged support.
See the [GitHub Actions guide](https://github.com/samarth1412/Context-Trace/blob/main/docs/ci.md)
for the PR workflow and exit codes.

## Quickstart

```bash
contexttrace verify-demo unsupported_claim --report
contexttrace demo --dataset refund_policy
contexttrace report --last --open
```

Learn the workflow through
[six reproducible failure investigations](https://github.com/samarth1412/Context-Trace/tree/main/examples/investigations),
then run the
[LangChain and LlamaIndex regression gates](https://github.com/samarth1412/Context-Trace/tree/main/examples/integrations).
The public examples use fictional data and need no model API.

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

In 1.3.1 a dropped condition can fail diagnosis, comparison and endpoint
replay even when answer support stays at 100%. The example below uses a
linked question and answer. Capture both the original and selected text
before running an integrity check.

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
contexttrace inspect trace.json --fail-on evidence_integrity --fail-on unknown_integrity
contexttrace diagnose trace.json --fail-on any_issue
contexttrace repair trace.json --out repair.md
```

The audit runs locally with no model or network calls. Missing lineage stays
unknown, and the stable claim verifier remains unchanged. See the
[evidence-integrity contract](https://github.com/samarth1412/Context-Trace/blob/main/docs/evidence-integrity-v1.3.md)
and [offline regression walkthrough](https://github.com/samarth1412/Context-Trace/blob/main/docs/regression-testing.md).

With `log_chunk_text=False` the SDK removes lineage metadata, including the
parent source and declared text. Run integrity checks before redaction. Portable
JSON files such as `trace.json` remain full-text exports.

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

- Repository: https://github.com/samarth1412/Context-Trace
- Documentation: https://github.com/samarth1412/Context-Trace/tree/main/docs
- Issues: https://github.com/samarth1412/Context-Trace/issues
- Changelog: https://github.com/samarth1412/Context-Trace/blob/main/CHANGELOG.md
