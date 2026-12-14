# Where did the prompt lose a required clause?

**ContextTrace 1.6.0rc1 · maintainer-run · offline component replay**

Six saved retrieval outputs from three public codebases went through two real
prompt formatters. The formatter inputs are the three retrieved chunks in each
of the two numbered smoke traces per project. The test kept each original
answer fixed. The budget limits and missing observations are controlled changes
we added after formatting. No app server, retriever or generator ran here.

| Expected result from the selected prefix | Cases | Reported result |
|---|---:|---|
| Required span remained | 72 | 72 retained |
| Lost during budgeting | 16 | 16 at budget |
| Lost during prompt assembly | 16 | 16 at assembly |
| Lost with budgeting unobserved | 16 | 16 between source and assembly |

All 48 losses blocked. **Answer support also fell on every loss.** This replay
checks whether stage capture can distinguish two ways of producing the same
truncated prompt. It provides no evidence of extra detection over answer support.

Of the 72 retained cases, 40 passed. The other 32 blocked because the answer
regressed (12), capture was incomplete (14), or both (6). A reviewer can
inspect those reasons separately from the state of the declared clause.

## Method

The runner reads two immutable Git blobs, checks their SHA-256 digests and
executes only the reviewed, standalone function from each.

- [vinzenzu/localRAG · context_formatting](https://github.com/vinzenzu/localRAG/blob/b48ea5629eb807f33126ae56410b3c2745becb1f/src/rag_chat.py#L115) numbers documents and flattens newlines.
- [taha-parsayan/Ollama-and-HuggingFace-RAG-Engine · format_docs](https://github.com/taha-parsayan/Ollama-and-HuggingFace-RAG-Engine/blob/65217fff190da07ee19903835f19a129c05f6c6a/main.py#L64) joins them with blank lines.

One manually chosen span per input must occur exactly once in the full
formatted prompt. The runner records that prompt as a single source. Each
formatter and input pair gets one unchanged control and three character
limits (384, 768, 1536) applied at each of three capture settings. A separate
literal substring check on the expected prefix determines retention. The
injected step and capture setting determine the most precise observable
location. Repeated combinations share data and labels. These 120 comparisons
are drawn from six inputs and cannot estimate a production error rate.

## Reproduce offline

Use local clones named `localRAG` and `ollama-hf-rag-engine` containing
the revisions linked above. The script reads committed blobs and ignores
working tree edits. From the release checkout with the LangChain extra installed,
run

```bash
python benchmarks/real_world_rag/prompt_replay.py --repos .contexttrace/real_world_repos --out out/prompt-replay.json
diff benchmarks/real_world_rag/prompt_results.json out/prompt-replay.json
```

[Runner and declarations](prompt_replay.py) · [Per-comparison results](prompt_results.json) · [Original smoke traces](README.md)
