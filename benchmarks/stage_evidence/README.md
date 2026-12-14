# Evidence selection pilot

**The staged check held all 30 injected regressions for review.** It identified
the exact stage and all affected items on 24. On six, an intermediate snapshot
was missing. A direct stage-aware text assertion matched its decisions on these
fixtures. The reason to adopt the SDK here is the reusable capture, coverage,
replay and PR reporting.

## Results

| Method | Blocked among 30 losses | Blocked among 30 benign edits | Exact stage and items among 30 losses |
|---|---:|---:|---:|
| ContextTrace 1.3.0 claim comparison | 0 | 0 | Unavailable |
| ContextTrace 1.3.0 inspection | 24 | 12 | Unavailable |
| Normalized substring assertion at both stages | 30 | 6 | 24 |
| ContextTrace 1.5.0.dev0 staged check | 30 | 6 | 24 |

[All 60 paired results](results.json) · [Frozen inputs](manifest.json) · [Study runner](run.py)

- The old claim comparison stayed green because the answer and its direct
  support survived each change. Single-selection inspection missed all six
  complete document removals. It flagged all six benign split selections
  and all six paraphrases.
- The staged check reported incomplete evidence on 12 pairs. Six had a
  skipped ranking snapshot and a real loss at that step. The other six
  were manually authored paraphrases that preserved meaning and failed
  verbatim matching. They account for every benign block in the new check.
- Counting incomplete observations as misses gives **24/30 confirmed
  detections** and six missed confirmations. The skipped-step cases showed
  an interval. Treating every block as a confirmed loss would exaggerate
  performance. The assertion also could not locate the six skipped steps.
- The scope-aware assertion uses the same source inventory and stage
  outputs. For a small fixed pipeline with a few known conditions this
  assertion may suffice.

The manifest has three authored source groups, ten changes per group and
two implementations. One uses LangChain runnables. The other writes the
portable contract using plain Python. Each compares a fresh baseline to a
candidate. Clean variants cover unchanged text, reordering, whitespace,
split siblings and paraphrase. Faults cover early and late answer cuts, a
whole missing source, a missing condition and a loss across a gap. The
runner checks the manifest hash before scoring. Labels are used for scoring
only. The 1.3.0 reader gets the same requirements on each surviving fragment
and scores the same final selection.

This is a development pilot with correlated synthetic cases. Three authored
source groups are too few to support generalization claims or a meaningful
estimate of differences across production applications. There are no
independent user trials, naturally observed failures or measured developer
setup times in these results.

## Public ranking function

The [maintainer-run check](public_ranker.py) uses the reciprocal rank fusion
function in the [pinned RAG From Scratch notebook](https://github.com/langchain-ai/rag-from-scratch/blob/1fdb7d0e4f1d3e731c8397332452715512f18667/rag_from_scratch_5_to_9.ipynb).
It verifies the exact function's SHA-256 before loading it. The other notebook
cells, API setup and model calls are excluded. Serialization uses LangChain
Core and accepts locally constructed Document objects. The application inputs
and downstream top-k change were authored for this experiment.

Reducing the limit from two documents to one produced a report-only warning
at `top_k`, with two missing eligibility items and unchanged answer support.
Restoring the limit passed. See the [redacted run](public_result.json).
This exercise verifies compatibility with a public function. It provides
no evidence of external adoption or an upstream defect.

## Timing

The [local timing run](timing.json) used CPython 3.14.6 on macOS arm64.
The [harness](timing.py) repeats the same pair 100 times after five warmups.
Each trace starts with ten 2,048-byte sources. Two stages reorder and
compress the inputs. One candidate selection is shortened to 1,024 bytes
before trimming. Both JSON traces together occupy 171,740 bytes.

| Measurement | Local result |
|---|---:|
| In-memory audit and diff, p50 | 4.574 ms |
| In-memory audit and diff, p95 | 6.207 ms |
| Peak additional traced Python allocations in one separate check | 86,868 bytes |
| Fresh Python process and CLI version command, median of three | 621.725 ms |

The integrity timings include both audits and the comparison. They exclude
selector execution, model inference, answer verification, JSON I/O and CLI
startup. No network or model calls are needed by the check. Timing varies
by machine and loaded optional dependencies.

## Reproduce

Run at the root of a checkout with historical commit `1c4012b` available.
Use a fresh virtual environment with Python 3.11 or newer.

```bash
python -m pip install "./packages/contexttrace[langchain]" "langchain-core==1.6.6"
work=$(mktemp -d)
git archive 1c4012ba2e936ecf98f42badd94fc453f0e84ba1 packages/contexttrace/contexttrace | tar -x -C "$work"
python benchmarks/stage_evidence/run.py --reference "$work/packages/contexttrace" --out "$work/results.json"
diff benchmarks/stage_evidence/results.json "$work/results.json"
python benchmarks/stage_evidence/timing.py
```

For the separate public integration, download the pinned notebook and run
the local check. Review the function and hash before updating the pin.

```bash
curl -fsSL https://raw.githubusercontent.com/langchain-ai/rag-from-scratch/1fdb7d0e4f1d3e731c8397332452715512f18667/rag_from_scratch_5_to_9.ipynb -o "$work/fusion.ipynb"
python benchmarks/stage_evidence/public_ranker.py "$work/fusion.ipynb"
```
