# Where did the condition disappear?

In the [offline FAQ app](../examples/langchain_stages/run.py), both reranking and
compression can remove the unused-item requirement. The final answer still quotes
the right return window. The captured selection history tells a reviewer which
step to inspect.

## Try the app

Use Python 3.11 and the release candidate checkout. The demo uses synthetic
records and local LangChain runnables. No model credentials are required.

```bash
python -m pip install "./packages/contexttrace[langchain]" "langchain-core==1.6.6"
python examples/langchain_stages/run.py
```

To inspect one incident, regenerate both traces from the app.

```bash
mkdir -p .contexttrace
python examples/langchain_stages/run.py --scenario fixed > .contexttrace/base.json
python examples/langchain_stages/run.py --scenario truncate > .contexttrace/current.json
contexttrace compare .contexttrace/base.json .contexttrace/current.json --ci --show-ids
contexttrace repair .contexttrace/current.json
```

The comparison intentionally exits 1. The local repair plan includes the missing
clause. Use `drop` to lose the entire FAQ in reranking, `gap` to skip the
intermediate capture, and `split` to keep the question and answer in separate
documents. Regenerate `current.json` with `fixed` and repeat the comparison to see
the successful repair.

## Instrument your selector

Start with complete LangChain documents with stable IDs and structured FAQ
fields. Here `rows` yields triples of document, question and answer. Both
fields must be present in the source. The integration adds six nonblank lines
including the import if the application already supplies its selectors and answer function.

```python
from contexttrace import LangChainEvidence, bind_langchain_qa

docs = [bind_langchain_qa(doc, question=q, answer=a) for doc, q, a in rows]
run = LangChainEvidence(docs, scope="unit")
run.select("rerank", ranker)
selected = run.select("compression", compressor)
trace = run.trace(query=query, answer=generate(selected))
```

For policies with other requirements, use `bind_langchain_evidence_lineage`
with the full document as both arguments and declare `material_spans`.
Use a fresh recorder for each request. `select` accepts a synchronous callable
or a runnable with `invoke`. It runs once on copies of the current documents.
The recorder preserves its own snapshots so later mutations cannot rewrite
earlier evidence. Apply all document transformations through the recorder, including
the final prompt selection. Pass the returned documents directly to generation.

For an async pipeline, await each step in order. `aselect` accepts a runnable
with `ainvoke` or an async callable returning an iterable of documents.

```python
async def capture(docs, query, ranker, compressor, generate):
    run = LangChainEvidence(docs)
    await run.aselect("rerank", ranker)
    selected = await run.aselect("compression", compressor)
    return run.trace(query=query, answer=await generate(selected))
```

Use the bound documents from the previous example. Each request needs its own
recorder. Overlapping steps on one recorder raise an error. Cancellation leaves
the last completed snapshot intact, so retry the cancelled stage by name.

- Preserve `metadata["contexttrace_parent"]` on every output. New fragments
  need unique final context IDs. Selector order and regenerated IDs can change.
- With `scope="unit"`, each required item must appear in at least one selected
  fragment from its own source. A question and answer may live in different
  fragments. A single required item must be intact in one fragment. With
  `scope="fragment"`, every selected fragment must contain every required item.
- For repeated text, declare the required item's zero-based `start` offset in
  the stripped source string. Set `metadata["contexttrace_start"]` to the
  selected fragment's source offset when it would be ambiguous. Offsets count
  Python characters. When a selector changes the text, update the offset.
- Use `capture=False` to execute a step without recording its output. A
  missing intermediate snapshot produces an interval and incomplete coverage.
  The final selection must be captured. A fully observed empty list means the
  selector returned nothing.
- A paraphrase can violate verbatim preservation. Review it separately for
  semantic correctness. Start with `--report-only` for abstractive pipelines.

## What a trace proves

The portable trace keeps only the final documents in `contexts`. The answer
verifier sees those documents. `metadata.contexttrace_evidence` stores the
`stages/1.0` source inventory, required parts, scope and ordered snapshots. Each
output has a source link and text. The final snapshot must match the contexts by
ID and content. The source inventory supplies the initial input. Each subsequent
stage receives the previous output. The [plain Python adapter](../benchmarks/stage_evidence/run.py)
demonstrates this format outside LangChain.

The auditor recomputes presence from captured text. It reports the beginning of
the last observed run of absence for each missing item. A restoration clears the
earlier loss. A skipped observation prevents attributing the change to a single
step. Absent units produce one issue per missing required item. The reviewer can
see which items are affected, and retention keeps the same denominator.

A changed source, required item, scope or stage list breaks comparability with
the reviewed baseline. Duplicate IDs, unknown parents and inconsistent snapshots
cannot establish retention. The policy relies on the application recording
truthful, complete selections. It cannot see a source the application never
registered or a prompt transformation after the last capture.

## Privacy and rollout

A portable trace and a saved suite include private source and stage text.
Keep them local. Disabling chunk logging strips the entire evidence namespace
during SDK persistence. The [CI comparison](ci.md) exposes labels only with
`--show-ids`. Choose public labels before enabling that flag.

Pin an action revision containing this reader for staged traces. The standalone
Atlas example still pins its original single-selection reader. Existing
single-selection traces continue to work. The strict 0.3 suite accepts staged
baselines and requires full capture on every replay. Use the
[study results](../benchmarks/stage_evidence/README.md) to decide whether the
additional instrumentation is useful for your pipeline.
