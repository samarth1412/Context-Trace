# A correct return window can hide a missing condition

**ContextTrace engineering case study · 1.6.0rc1**

A returns assistant answers “Atlas accepts returns within 30 days.” A developer
shortens the documents sent to the model. The selected text still supports the
answer, but the eligibility FAQ has lost “The item must be unused.”

[Explore the seven synthetic runs](demo/index.html) · [Reproduce locally](dashboard.md)

![The eligibility answer survives reranking, then disappears during compression. Answer support stays at 100% and required evidence retention drops to 75%.](demo/preview.png)

## Separate the question from the evidence contract

The answer verifier asks whether selected text supports a claim. An evidence
check asks which reviewed requirements survived selection. In this example
the answer stays at 100% support while required evidence falls from four items
to three. This says nothing conclusive about user harm. It does identify the
specific change that a reviewer can investigate.

The baseline owns the source inventory and required items. A recorder runs
each document selector once and keeps its output linked to the source. Only
final contexts reach answer scoring. The comparison replays those observations,
checks source identity and finds the last transition from present to missing.
If a step went unobserved, the report shows an interval. If an entire document
disappears from a complete selection, it accounts for each missing requirement.

The dashboard and CI consume the same decision. A second scoring implementation
in the browser would risk showing a different outcome to the person reviewing
the PR. The browser handles navigation, diagram layout and filtering. Python
owns the evidence check. A separate redacted export excludes original text.

## When exact matching is too strict

In the [60-pair development pilot](../benchmarks/stage_evidence/README.md),
a normalized stage-aware substring assertion matched the staged checker. Both
also blocked six benign rewrites. This motivated a small opt-in experiment
for FAQ answers. Code checks source identity, capture completeness, item shape
and protected terms first. A pinned local classifier then evaluates entailment
in both directions. One-way support can miss an added or removed restriction.

| Authored group | Strict blocks | Blocks with allowance | Warnings with allowance |
|---|---:|---:|---:|
| 30 injected losses | 30 | 30 | 0 |
| 30 benign changes | 6 | 0 | 6 |
| 9 additional meaning changes | 9 | 9 | 0 |

[Scoring script](../benchmarks/stage_evidence/semantic.py) · [Pair-level results](../benchmarks/stage_evidence/semantic_results.json)

The six warnings represent three paraphrases repeated across two implementations.
The extra nine controls were authored for development. The score threshold was
selected during development. These counts support a regression test, and provide
insufficient evidence for a production error rate. A warning preserves the
verbatim mismatch. It never changes the measured retention to 100%.

## Test the explanation on public application code

An [offline replay](../benchmarks/real_world_rag/prompt-results.md) used
two public prompt formatters and six saved retrieval outputs. Controlled cuts
at two different steps produced the same final text. The checker correctly
located 32 losses at an observed step and reported an interval for 16 with
incomplete capture. All 48 also showed a drop in answer support.
The replay tests localization. Independent production trials are still open.

## Trade-offs and next experiment

A complete trace can contain sensitive clauses and be larger than a verdict.
The local report embeds those observations. The reviewer kit uses only fictional
data. Strict CI needs neither a model nor a hosted service.

The [original timing run](../benchmarks/stage_evidence/timing.json) measured
6.2 ms p95 for in-process integrity comparison on one repeated pair. It excludes
semantic inference, claim verification, browser rendering and startup.
A fresh model evaluation needs source-disjoint cases and independent labels.
A developer study should measure time to a correct diagnosis and verified
repair, along with disputed blocks. No independent reviewer results have been
collected for this kit.
