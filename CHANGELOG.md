# Changelog

All notable changes to ContextTrace will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project uses semantic versioning after public release.

## [1.5.0.dev0] - Unreleased

### Added

- `LangChainEvidence` runs document selectors and captures their outputs.
  `bind_langchain_qa` derives linked requirements from structured records.
- The staged reader locates dropped units and missing items, preserves
  source offsets for repeated text and reports intervals across missing steps.
- [Offline example and capture contract](docs/stage-evidence.md) and a
  [maintainer-run comparison](benchmarks/stage_evidence/README.md).

## [1.4.0] - Unreleased

### Added

- Evidence Regression CI with separate answer support, required evidence retention
  and coverage. `contexttrace compare --ci` emits redacted Markdown or versioned JSON.
- An opt-in `suite create --require-integrity` policy for reviewed requirements
  and complete capture on endpoint replay.
- A GitHub Action comparison mode that reads the baseline from the PR base,
  plus the [Atlas demo](examples/evidence_ci) and [upgrade notes](release/v1.4.0.md).

## [1.3.1] - Unreleased

### Fixed

- Omit parent sources and declared span text from SDK lineage metadata when
  chunk logging is disabled, including during explicit trace uploads.
- Fail the unknown-integrity gate on empty input and reject malformed lineage.
- Propagate observed evidence loss into diagnosis, QA, repair, comparisons
  and replay. Require a comparable baseline before reporting a resolution.
- Preserve claim-only verification and existing suite formats. See the
  [upgrade notes](release/v1.3.1.md) for changes to exit behavior.

## [1.3.0] - 2026-10-01

### Added

- Deterministic evidence-lineage capture and local integrity checks for dropped
  linked parts, dropped declared material spans, and selected text that cannot
  be traced to its captured source unit.
- Evidence-integrity output in `contexttrace inspect`, repeatable CI exit gates,
  evidence-backed repair-plan guidance, and fictional offline LangChain- and
  LlamaIndex-shaped examples.
- Dependency-optional LangChain and LlamaIndex binding helpers that clone selected
  framework objects, attach parent-source lineage, and preserve the metadata through
  existing callback context logging.
- A hash-locked offline acceptance benchmark with disjoint development and
  held-out cases, exact outcome scoring, per-issue and framework slices, and
  fail-closed gates for missed issues, unknown handling, and remote calls.

### Changed

- Preserved the stable verifier and its default behavior while reporting
  uncaptured or malformed transformation lineage as unknown rather than
  inferring evidence loss.

## [1.2.0] - 2026-09-15

### Added

- An experimental, opt-in `hybrid_v2` verifier for metadata-free date, version,
  lifecycle, temporal-query, unresolved-conflict, and evidence-gap reasoning.
- A separate `ClaimVerificationHybridV2` schema and provenance identity so
  successor research cannot silently change `ClaimVerificationV1` artifacts.
- Six reproducible failure investigations, two runnable framework CI gates,
  and two captioned animated demos for the public debugging workflow.

- Query-conditioned exact-offset verification for short answer fragments such
  as names, dates, numbers, and single terms in the opt-in v2.1 profile.
- Hash-locked same-ID development comparisons against cached RAGAS and
  RAGChecker outputs, with fail-closed coverage, error, adapter, and input-
  binding checks.
- Pinned, offline same-ID MiniCheck and RefChecker runners with exact source,
  model, dependency, inference-setting, and resume-state audits. RefChecker
  uses a local Gemma extractor through Ollama and its official NLI checker;
  neither runner calls a paid provider.
- Fail-closed checkpoint overwrite protection and an official-wheel fallback
  that verifies RefChecker's PyPI artifact hash and every installed package file.
- Conservative same-source grouped-claim NLI routing for the opt-in v2.1
  profile. Only claims with complete deterministic material-fact coverage may
  share a model call; non-entailing groups fail closed as unverifiable.

### Changed

- Kept `verify_trace` on the frozen `semantic_v1_calibrated` verifier and
  taxonomy `1.0`; experimental behavior requires an explicit opt-in entry point.
- Documented the controlled negative result: `hybrid_v2` caught more faults but
  produced substantially more false alarms and underperformed the stable default
  on the balanced release-gate measure.
- Reduced the visible ARES development false-green rate from `0.085` to `0.000`
  and raised failure-label macro-F1 from `0.912` to `0.995`; these are visible
  development results, not untouched or SOTA evidence.
- Omit oversized query cues from NLI premises instead of prefix-truncating
  source-bearing prompts ahead of selected evidence.
- Reduced the visible RAGTruth development NLI-call rate from `0.638` to
  `0.372`, while retaining zero dangerous false greens.
- Corrected the RAGTruth development adapter to preserve native contradictory,
  supported, unsupported, and mixed claim-verdict structure instead of
  collapsing every non-green answer into partial support. On the locked visible
  200-case comparison, macro-F1 is `0.561` versus RAGAS at `0.152`. This is
  visible development evidence, not an untouched or SOTA result.
- Completed the nine-row same-ID development matrix. ContextTrace macro-F1 is
  `0.561` on RAGTruth versus RAGAS `0.152`, MiniCheck `0.248`, and RefChecker
  `0.328`; on ARES it is `0.995` versus `0.471`, `0.897`, and `0.724`. CRAG is
  reported only as proxy agreement. These are visible development results, not
  untouched or SOTA evidence.

## [1.1.0] - 2026-07-22

### Added

- The `1.1.0` release, validated through the `1.1.0rc1` TestPyPI candidate,
  including versioned public JSON
  schemas, artifact provenance, strict privacy controls, streaming-safe capture,
  concurrent integration isolation, verification limits, and batch verification.
- Python 3.10--3.13, optional-integration, dependency-audit, 80% coverage, and
  cross-platform wheel quality gates.
- Golden TraceV1 compatibility coverage and adversarial tests for nested
  redaction, stream chunking, queue saturation, concurrency, and oversized input.
- `contexttrace repair` and SDK helpers for evidence-backed, root-cause-specific
  repair plans, optional corpus audit, and post-fix regression commands.

## [1.0.0] - 2026-06-29

### Added

- Regression coverage for bare numeric answers, exact short-answer evidence,
  local negation, cardinal-versus-ordinal boundaries, and names with middle
  initials.
- Same-ID RAGAS and DeepEval calibration rows for the 200-case ARES NQ example
  sample, including confidence intervals and a checksummed review bundle.
- A pinned, checksum-verified CRAG Task 1 v5 streaming adapter, deterministic
  200-row calibration track, independent-review packet, and CRAG-specific proxy
  acceptance report.
- A 200-row same-ID CRAG RAGChecker calibration with real reference-answer
  provenance, complete diagnostic coverage, evaluator agreement statistics,
  and a checksummed review-pending bundle.
- A fail-closed broad-SOTA evidence gate covering release-bundle integrity,
  external dataset count, independent review, metric thresholds, confidence
  intervals, same-ID competitor rows, and Diag-150 freeze status.
- A public benchmark card and machine-generated SOTA status report.
- A complete same-ID RAGAS `0.4.2` comparison on the 200-case primary RAGTruth
  sample, including resumable high-output-token evaluation and bundled baseline
  scores.

### Changed

- Declared the Python SDK and CLI stable at `1.0.0` after full package, API,
  benchmark, build, and clean-install verification.
- Removed generated runtime state and benchmark outputs from version control;
  release evidence is now distributed as a checksummed GitHub release asset.
- Consolidated duplicate integration and usage documentation, removed obsolete
  migration notes and placeholder media, and replaced the historical readiness
  diary with a concise evidence policy.
- Improved exact evidence-span localization and prevented substring-only or
  unrelated-negation matches from changing short-answer verdicts.
- Hardened external benchmark identity by disambiguating repeated ARES IDs and
  rejecting duplicate case IDs after generic normalization.
- Included machine-readable baseline scores in external release bundles whenever
  competitor candidates are evaluated.
- Flattened supplied context provenance metadata during generic case-pack
  normalization instead of nesting it under a second `metadata` key.
- Hardened RAGChecker resume behavior against changed inputs, references, or
  evaluator configuration and recorded exact input/reference hashes.
- Moved the two assisted RAGTruth taxonomy corrections into the source review
  JSONL and regenerated the canonical 200-case bundle at failure macro-F1
  `0.955`, root-cause accuracy `0.955`, span overlap `0.786`, and zero dangerous
  false greens.
- Included RAGTruth `baseline_results.json` in release bundles whenever
  candidate rows are scored.

## [0.9.0] - 2026-06-05

### Added

- Claim output now separates `support_status`, `truth_status`, and `source_status` so grounded evidence is not presented as independent truth.
- Judge mode now sends selected evidence spans with char-offset metadata instead of broad retrieved contexts.
- Optional `contexttrace[nli]` and `contexttrace[nli-onnx]` extras plus `--mode nli` for local claim-versus-span entailment and contradiction checks.
- Local NLI model loading is explicit and offline-only through `CONTEXTTRACE_NLI_MODEL_PATH`; ContextTrace never downloads NLI models automatically.
- `contexttrace nli-calibrate` for measuring local NLI exact-match rate, entailment precision, contradiction recall, dangerous false-green rate, citation match, and latency against bundled golden cases.
- Local source trust and freshness scoring from trace metadata such as `source_authority`, `source_timestamp`, `source_version`, `canonical`, and `canonical_source`.
- Source-aware claim statuses: `grounded_but_stale`, `grounded_but_conflicted`, `grounded_by_low_authority_source`, and `supported_by_canonical_source`.

### Changed

- Verification and QA reports now say "grounded" for span-backed support and explicitly note that grounding is not a truth or freshness guarantee.
- Verification reports now include a Source Trust & Freshness section showing authority, canonical-source, version, timestamp, conflict, and newer-source signals.

## [0.8.0] - 2026-06-04

### Added

- First-class local judge providers for Ollama, LM Studio, vLLM, and local OpenAI-compatible servers.
- `contexttrace judge-calibrate` for scoring a configured local judge against bundled golden RAG failure cases, including exact-match rate, contradiction recall, citation match, abstention match, and dangerous-miss rate.
- Local JSON judge cache at `.contexttrace/judge_cache.json` with deterministic claim/context/model/prompt cache keys.
- Local-only/offline enforcement that blocks remote judge URLs while `local_only: true` is active.
- Optional `contexttrace[local-ml]` extra and `--mode local_ml` verifier mode with offline hash embeddings by default and local SentenceTransformers model-path support.
- Role-aware semantic contradiction checks for location, attribution, causal direction, version, number, URL, and negation conflicts.
- Adversarial verification benchmark cases for local-first privacy, endpoint, numeric, version, and relation mistakes.
- OpenTelemetry export spans aligned with modern GenAI/OpenInference-style span kinds for retrieval, LLM answers, verification, and agent/tool events.

### Changed

- Judge docs and CLI help now present Ollama/local providers as the default higher-accuracy path, with remote judges explicitly opt-in.
- `contexttrace init` writes local judge cache settings by default.

## [0.7.0] - 2026-06-04

### Added

- `contexttrace suite create` for turning saved portable RAG traces into local regression-suite cases.
- `contexttrace suite run` for replaying saved queries against a RAG endpoint, running evidence QA, comparing against the baseline trace, and exiting non-zero when cases fail.
- `contexttrace suite add`, `suite list`, `suite remove`, and `suite prune` for managing suite cases as failures are discovered, fixed, or retired.
- `contexttrace suite report` for local HTML regression-suite reports with failed cases, resolved failures, and claim-level QA summaries.
- Regression-suite examples, a GitHub Actions starter workflow, and validation-story docs for the saved-failure-to-CI workflow.

## [0.6.0] - 2026-06-04

### Added

- `contexttrace audit-benchmark --case-set real` for validating retrieval-audit labels against bundled public OSS documentation and GitHub issue cases.
- Public-source audit benchmark cases covering retrieval misses, chunking issues, reranking failures, corpus gaps, answer overreach, stale sources, insufficient context, and clean retrieval.
- `capture_rag_trace` and `write_rag_trace` helpers for exporting in-memory RAG artifacts to portable `contexttrace verify` JSON.
- `contexttrace capture endpoint` for turning one live RAG endpoint response into portable `contexttrace verify` JSON, with optional immediate verification and local HTML report generation.
- `contexttrace capture response` for turning a saved RAG endpoint response JSON file into the same portable verification trace format.
- `contexttrace inspect trace.json` for checking portable trace shape, extracted claims, context IDs, citation references, warnings, and suggested next commands before verification.
- `contexttrace qa trace.json --corpus docs/` for running inspect, verify, optional corpus audit, risk scoring, and prioritized next actions in one local workflow.
- Retrieval audit diagnostics now include failure stages, evidence status, diagnostic signals, failure paths, developer summaries, and prioritized recommended actions.
- Validation pack docs for recording public-source RAG app runs and saved-response debugging workflows.
- Public RAG app validation harnesses, including an end-to-end LangChain/Ollama/FAISS run against a public RAG repository.

## [0.5.0] - 2026-06-04

### Added

- `contexttrace audit trace.json --corpus docs/` for local corpus-level retrieval failure diagnosis.
- Retrieval audit labels for retrieval misses, reranking failures, chunking issues, corpus gaps, answer overreach, stale sources, and insufficient context.
- Local HTML audit reports that explain whether unsupported claims failed because retrieval missed evidence, the source corpus lacks coverage, or generation overclaimed.

## [0.4.0] - 2026-06-04

### Added

- `contexttrace compare baseline.json current.json` for local regression diffing across two claim-level verification runs.
- `contexttrace compare --json --report --fail-on ...` for CI-friendly detection of new unsupported claims, citation regressions, support-rate drops, should-abstain flips, and new root causes.
- Local HTML regression reports that show metric deltas, new failures, resolved failures, root-cause changes, and raw JSON summaries.

## [0.3.0] - 2026-06-03

### Added

- Document-backed verification benchmark cases sourced from ContextTrace docs and release artifacts.
- External verification benchmark case set sourced from Qdrant, Chroma, Haystack, LangChain docs, and public Chroma GitHub issues.
- `contexttrace verify-benchmark --case-set external|all` for running third-party benchmark cases.
- `contexttrace verify-benchmark --report` for local HTML benchmark reports with misses to inspect.
- Claim and evidence sentence splitting safeguards for version numbers and file paths.
- Evidence span metadata with character offsets and stable span hashes in verification output.
- Required, matched, and missing fact diagnostics for claim-level verdicts and reports.
- Claim-level root-cause diagnosis for retrieval misses, answer overreach, wrong citations, conflicting contexts, insufficient context, and should-have-abstained failures.

## [0.2.0] - 2026-06-03

### Added

- Local claim-level evidence verification through `contexttrace verify`.
- Bundled `contexttrace verify-demo` golden traces for PyPI users.
- Portable RAG trace schema for query, answer, retrieved contexts, optional citations, and metadata.
- Atomic claim decomposition, `partially_supported` verdicts, evidence highlighting, and `--fail-on` CI gates for verification.
- Local semantic verification mode and bundled `contexttrace verify-benchmark` precision/recall benchmark.
- Rule-based claim extraction, deterministic evidence matching, support verdicts, citation mismatch detection, abstention judgment, local HTML verification reports, demo traces, and pytest coverage.
- PyPI release metadata, `contexttrace --version`, build workflow, and release documentation.
- SDK-first trace logging for RAG pipelines.
- FastAPI backend with API-key authentication.
- SQLAlchemy models and Alembic migrations for traces, chunks, answers, citations, failure reports, eval sets, external RAG endpoints, and agent events.
- Citation verification with provider-based LLM judge abstraction.
- Failure classification and suggested fixes.
- Local HTML report generation.
- Batch evaluation and GitHub Action CLI support.
- Next.js dashboard, reports, trace detail pages, and hosted playground.
- LangChain, LlamaIndex, FastAPI middleware, LangGraph beta, and OpenTelemetry integrations.
- Hosted playground document parsing, chunking, retrieval strategy comparison, and sample datasets.
- Context policy runtime diagnostics.
- Public benchmark pipeline and website benchmark data export.
- Practical RAG reliability score.

## [0.1.0] - 2026-05-31

### Added

- Initial open-source launch baseline.
