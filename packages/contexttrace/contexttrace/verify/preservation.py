"""Optional local review of a single rewritten FAQ answer in a complete staged trace."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Callable

from contexttrace.evidence_integrity import (
    EVIDENCE_METADATA_KEY,
    SELECTED_TEXT_NOT_IN_SOURCE,
    _normalize,
)
from contexttrace.stages import STAGE_VERSION
from contexttrace.verify.local_nli import NLIResult
from contexttrace.verify.semantic_core_v2.constants import NLI_MODEL_REVISION
from contexttrace.verify.semantic_core_v2.nli import build_pinned_nli

Classifier = Callable[[str, str], NLIResult]
THRESHOLD = 0.95
GUARDS = re.compile(
    r"\d+(?:[.,]\d+)*|[%$€£<>≤≥]|\b(?:no|not|never|without|except|unless|before|after|"
    r"optional|may|might|can|cannot|allowed|prohibited|more|less|at least|at most)\b|n't\b"
)


def local_classifier(path: str) -> Classifier:
    try:
        judge = build_pinned_nli(path)
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError("Could not verify the local NLI model.") from exc

    def classify(premise: str, hypothesis: str) -> NLIResult:
        try:
            return judge.classify_pair(premise, hypothesis)
        except Exception as exc:
            # Library errors can include local paths and input excerpts.
            raise ValueError("Local semantic review failed.") from exc

    return classify


def _eligible_pair(result: dict[str, Any]) -> tuple[str, str] | None:
    diff = result["evidence_integrity"]
    findings = diff["new_issues"]
    if (
        len(findings) != 1
        or findings[0]["type"] != SELECTED_TEXT_NOT_IN_SOURCE
        or diff["baseline_status"] != "complete"
        or diff["unmatched_baseline"]
        or len(diff["current_issues"]) != 1
        or result["summary"]["claim_regression"]
    ):
        return None

    unit = findings[0]["source_unit_id"]
    before, after = (
        result[side]["metadata"].get(EVIDENCE_METADATA_KEY, {}) for side in ("baseline", "current")
    )
    if any(
        c.get("schema_version") != STAGE_VERSION or c.get("scope") != "unit" for c in (before, after)
    ):
        return None
    if {s["source_unit_id"].strip() for s in before["sources"]} != {
        s["source_unit_id"].strip() for s in after["sources"]
    }:
        return None
    final = after["stages"][-1]["name"]
    if findings[0]["transformation"] != final or diff["capture_gaps"] != [final]:
        return None
    if any(not s["complete"] for s in after["stages"]):
        return None
    source = next(s for s in before["sources"] if s["source_unit_id"].strip() == unit)
    parts = source.get("linked_parts", [])
    if (
        len(parts) != 2
        or source.get("material_spans")
        or any(not p.get("required", True) or "start" in p for p in parts)
    ):
        return None
    fields = {p["role"]: p["text"].strip() for p in parts}
    if set(fields) != {"question", "answer"}:
        return None
    question, answer = fields["question"], fields["answer"]
    if _normalize(source["source_text"]) != _normalize(question + " " + answer):
        return None

    def selection(record: dict) -> list[str]:
        return [
            f["text"].strip()
            for f in record["stages"][-1]["outputs"]
            if f["source_unit_id"].strip() == unit
        ]

    old, new = selection(before), selection(after)
    if len(old) != 1 or len(new) != 1 or _normalize(old[0]) != _normalize(source["source_text"]):
        return None
    if not new[0].startswith(question) or not new[0][len(question) :][:1].isspace():
        return None
    revised = new[0][len(question) :].strip()
    # Keep inference bounded and avoid accepting a truncated pair.
    if not revised or len((answer + revised).encode("utf-8")) > 400:
        return None
    return answer, revised


def review_preservation(result: dict[str, Any], classify: Classifier) -> dict[str, Any]:
    pair = _eligible_pair(result)
    if pair is None:
        return {"decision": "ineligible"}
    old, new = pair
    if Counter(GUARDS.findall(_normalize(old))) != Counter(GUARDS.findall(_normalize(new))):
        return {"decision": "protected_terms_changed"}
    forward, reverse = classify(old, new), classify(new, old)
    if any(
        not isinstance(r, NLIResult)
        or r.label not in {"entailment", "neutral", "contradiction"}
        or not 0 <= r.confidence <= 1
        for r in (forward, reverse)
    ):
        raise ValueError("Invalid local model judgment.")
    if all(r.label == "entailment" and r.confidence >= THRESHOLD for r in (forward, reverse)):
        decision = "likely_equivalent"
    elif any(r.label == "contradiction" and r.confidence >= THRESHOLD for r in (forward, reverse)):
        decision = "contradiction"
    else:
        decision = "uncertain"
    return {
        "decision": decision,
        "model_revision": NLI_MODEL_REVISION,
        "threshold": THRESHOLD,
        "forward": {"label": forward.label, "score": forward.confidence},
        "reverse": {"label": reverse.label, "score": reverse.confidence},
    }
