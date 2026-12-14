<h1 align="center">
  <img src="docs/assets/contexttrace-mark.svg" width="30" height="30" alt="">
  ContextTrace
</h1>

<p align="center">
  <strong>Find where your RAG pipeline lost a required fact.</strong><br>
  Trace evidence locally and check every pull request with a Python SDK and CLI.
</p>

<p align="center">
  <a href="https://pypi.org/project/contexttrace/"><img src="https://img.shields.io/pypi/v/contexttrace.svg?color=6248ed" alt="PyPI version"></a>
  <a href="packages/contexttrace/pyproject.toml"><img src="https://img.shields.io/badge/python-3.10%2B-3776ab" alt="Python 3.10 or later"></a>
  <a href="https://github.com/samarth1412/Context-Trace/actions/workflows/ci.yml"><img src="https://github.com/samarth1412/Context-Trace/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status on main"></a>
</p>

<p align="center">
  <a href="https://samarth1412.github.io/Context-Trace/demo/"><strong>Try the live demo</strong></a> ·
  <a href="https://samarth1412.github.io/Context-Trace/assets/demos/atlas-walkthrough.mp4">30-second tour</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="docs/ci.md">GitHub Actions</a> ·
  <a href="docs/evidence-case-study.md">Case study</a>
</p>

In the [Atlas returns example](https://samarth1412.github.io/Context-Trace/), the assistant says “Atlas accepts returns within 30 days.” The answer stays **100% supported** even after compression drops **“The item must be unused.”**

ContextTrace tracks the text you mark as required. Here, all four FAQ fields survive reranking, but only three reach the prompt. Select the missing field to see exactly what changed.

[![Atlas demo showing 100% answer support and 75% evidence retention. The eligibility answer disappears during compression.](docs/demo/preview.png)](https://samarth1412.github.io/Context-Trace/demo/)

## Quickstart

Use a fresh Python 3.10+ virtual environment. After installation, the synthetic demo runs offline without an API key, model download, or server.

```bash
python -m pip install contexttrace
contexttrace quickstart
```

| Run | Answer support | Required fields |
| --- | ---: | --- |
| Before fix | 100% | 3/4 · **BLOCK** |
| After fix | 100% | 4/4 · **PASS** |

Open the printed link. Select **Review fix** → **View repaired run** to see the eligibility clause return. The dashboard and CLI use the same comparison.

<details>
<summary><strong>Replay both checks in your terminal</strong></summary>

From the directory where you ran the quickstart, run each comparison separately. The first exits `1` for the regression. The second exits `0` for the repair.

```bash
cd .contexttrace/quickstart
contexttrace compare baseline.json candidate.json --ci --show-ids
contexttrace compare baseline.json fixed.json --ci --show-ids
cd ../..
```

The sample uses public identifiers. Omit `--show-ids` for private cases.

</details>

## Add a pull request check

Run this command from the root of your application repository.

```bash
contexttrace init --ci
```

Review the three files generated for the synthetic FAQ before committing them.

- [`capture.py`](packages/contexttrace/contexttrace/faq_example.py) runs the example selectors and records a fresh candidate.
- `baseline.json` defines the source text and fields the candidate must preserve.
- [`contexttrace.yml`](packages/contexttrace/contexttrace/github.yml) runs the comparison with read-only repository access.

1. Merge the pull request that adds the baseline. This first PR skips comparison.
2. Choose **Actions → ContextTrace evidence → Run workflow** to check the baseline.
3. On a test branch, set `TRUNCATE = True` in `evals/contexttrace/capture.py` and open a PR.

Expect a **warning** for the missing clause. The starter runs in report-only mode. Invalid inputs still fail the check. [Connect your pipeline and enable enforcement](docs/ci.md).

## Capture your own pipeline

For a LangChain FAQ, give each source a stable ID and declare the question and answer that must survive selection. Each selector runs once. The recorder saves a snapshot at each step. Only the final selection goes to the answer function.

```python
from contexttrace import LangChainEvidence, bind_langchain_qa


def capture(rows, query, rerank, compress, generate):
    sources = [
        bind_langchain_qa(doc, question=q, answer=a)
        for doc, q, a in rows
    ]
    run = LangChainEvidence(sources)
    run.select("rerank", rerank)
    selected = run.select("compression", compress)
    return run.trace(query=query, answer=generate(selected))
```

Each row contains a full document, its question, and its answer. Preserve `metadata["contexttrace_parent"]` when splitting or rewriting documents. See the [runnable example](examples/langchain_stages/run.py) and [stage capture guide](docs/stage-evidence.md) for async selectors and custom spans.

## Interpret a result

| Signal | Question it answers |
| --- | --- |
| Answer support | Does the final context support the claims the assistant made? |
| Evidence retention | Which required passages survived selection? |
| Coverage | Did the trace capture enough information to check each requirement? |

A supported claim can still come from an outdated source. A missing snapshot can limit the diagnosis to a range of steps. Strict checks require the original wording, so a valid paraphrase can trigger a finding. For FAQ rewrites, see [optional local semantic review](docs/dashboard.md#optional-local-semantic-review).

### What we tested

A [controlled replay](benchmarks/real_world_rag/prompt-results.md) covered 120 comparisons on six saved inputs. ContextTrace located 32 losses at a specific step and narrowed 16 to an interval. Answer support also fell in all 48 cases. This experiment measures how precisely the tool locates a loss. Production error rates remain unknown.

### Sharing results safely

Raw traces and HTML reports can contain source text and answers. Keep them out of Git. Use sanitized fixtures in CI and choose **Export JSON** in the dashboard for a redacted summary. See [privacy controls](docs/privacy.md).

## Documentation

| Task | Resources |
| --- | --- |
| Trace a request | [Python SDK](docs/sdk.md) · [Local storage](docs/local-mode.md) · [HTTP endpoints](docs/byo-rag-endpoint.md) |
| Debug a trace | [RAG and agent diagnostics](docs/quickstart.md) · [Verification modes](packages/contexttrace/README.md#local-verification-modes) |
| Connect a framework | [LangChain](docs/integrations/langchain.md) · [LlamaIndex](docs/integrations/llamaindex.md) · [LangGraph](docs/integrations/langgraph.md) · [FastAPI](docs/integrations/fastapi.md) |
| Investigate a failure | [Dashboard](docs/dashboard.md) · [Six worked examples](examples/investigations/README.md) · [Citation checks](docs/citation-verification.md) |
| Prevent regressions | [Replay suites](docs/regression-testing.md) · [GitHub Actions](docs/ci.md) · [Artifact schemas](docs/artifact-schemas.md) |
| Evaluate the methods | [Stage experiments](benchmarks/stage_evidence/README.md) · [Benchmark card](benchmarks/contexttrace_bench/BENCHMARK_CARD.md) · [Benchmark guides](docs/benchmarks.md) |

[Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/samarth1412/Context-Trace/issues) · [Security](SECURITY.md) · [Latest release](https://github.com/samarth1412/Context-Trace/releases/latest) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
