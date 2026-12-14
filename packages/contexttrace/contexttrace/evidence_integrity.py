from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from typing import Any, Iterable

from contexttrace.verify.schema import RAGTrace, TraceContext


EVIDENCE_METADATA_KEY = "contexttrace_evidence"

LINKED_PART_DROPPED = "linked_part_dropped"
MATERIAL_SPAN_DROPPED = "material_span_dropped"
SELECTED_TEXT_NOT_IN_SOURCE = "selected_text_not_in_source"
SOURCE_UNIT_DROPPED = "source_unit_dropped"
INVALID_LINEAGE = "invalid_lineage"
INTEGRITY_FIXES = {
    SOURCE_UNIT_DROPPED: "Retain the required source through selection or revise the reviewed policy.",
    LINKED_PART_DROPPED: "Preserve the complete linked source unit through context selection.",
    MATERIAL_SPAN_DROPPED: "Preserve the declared material span or reject the shortened selection.",
    SELECTED_TEXT_NOT_IN_SOURCE: "Repair or recapture source lineage before relying on the selected context.",
}


def integrity_unknown(audit: dict[str, Any] | None) -> bool:
    """No captured contexts (including an empty trace) cannot establish coverage."""
    return (
        not audit or audit["status"] == "not_captured" or audit["summary"]["unknown_contexts"] > 0
        or bool(audit.get("capture_gaps"))
    )


def build_evidence_lineage(
    *,
    source_unit_id: str,
    source_text: str,
    linked_parts: Iterable[dict[str, Any]] | None = None,
    material_spans: Iterable[dict[str, Any]] | None = None,
    transformation: str | None = None,
) -> dict[str, Any]:
    """Build namespaced metadata for deterministic source-to-selection checks."""

    unit_id = _required_text(source_unit_id, "source_unit_id")
    text = _required_text(source_text, "source_text")
    lineage: dict[str, Any] = {
        "schema_version": "1.0",
        "source_unit_id": unit_id,
        "source_text": text,
    }
    if linked_parts is not None:
        lineage["linked_parts"] = _build_parts(linked_parts, text, "linked_parts")
    if material_spans is not None:
        lineage["material_spans"] = _build_parts(material_spans, text, "material_spans")
    if transformation is not None:
        lineage["transformation"] = _required_text(transformation, "transformation")
    return {EVIDENCE_METADATA_KEY: lineage}


def audit_evidence_integrity(trace: RAGTrace) -> dict[str, Any]:
    """Report observed evidence loss from explicitly captured lineage metadata."""

    if EVIDENCE_METADATA_KEY in trace.metadata:
        from contexttrace.stages import assess_stages

        try:
            units, gaps = assess_stages(trace)
        except ValueError as exc:
            return _audit([_invalid_context("stages", str(exc))])
        result = _audit(units)
        result["capture_gaps"] = gaps
        if gaps and result["status"] == "complete":
            result["status"] = "partial"
        return result

    counts_by_id = Counter(context.id for context in trace.contexts)
    assessments = [
        _assess_context(context)
        if counts_by_id[context.id] == 1
        else _invalid_context(context.id, "Duplicate selected context ID.")
        for context in trace.contexts
    ]
    return _audit(assessments)


def _audit(assessments: list[dict[str, Any]]) -> dict[str, Any]:
    captured = [item for item in assessments if item["capture_status"] == "captured"]
    unknown = [item for item in assessments if item["capture_status"] != "captured"]
    issues = [issue for item in captured for issue in item["issues"]]
    if not captured:
        status = "not_captured"
    elif issues:
        status = "issues_found"
    elif unknown:
        status = "partial"
    else:
        status = "complete"
    counts: dict[str, int] = {}
    for issue in issues:
        issue_type = str(issue["type"])
        counts[issue_type] = counts.get(issue_type, 0) + 1
    return {
        "schema_version": "1.0",
        "status": status,
        "summary": {
            "total_contexts": len(assessments),
            "assessed_contexts": len(captured),
            "unknown_contexts": len(unknown),
            "issue_count": len(issues),
            "issue_types": counts,
        },
        "issues": issues,
        "contexts": assessments,
        "network_calls": 0,
        "model_calls": 0,
    }


def _context_findings(context: dict[str, Any]) -> list[dict[str, Any]]:
    """Keep stable identifiers without copying source excerpts into diffs."""
    return [
        {
            **{key: value for key, value in issue.items() if key != "missing_text"},
            "transformation": issue.get("transformation", context["transformation"]),
        }
        for issue in context["issues"]
    ]


def integrity_findings(audit: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [
        issue
        for context in (audit or {}).get("contexts", [])
        for issue in _context_findings(context)
    ]


def _captured_units(
    audit: dict[str, Any] | None,
) -> dict[tuple[str, str | None], dict[str, dict[str, Any]]]:
    groups: dict[tuple[str, str | None], dict[str, dict[str, Any]]] = {}
    for context in (audit or {}).get("contexts", []):
        if context["capture_status"] == "captured":
            key = (context["source_unit_id"], context["transformation"])
            selection_id = context["selected_context_id"] or context["source_unit_id"]
            groups.setdefault(key, {})[selection_id] = context
    return groups


def _issues_by_item(context: dict[str, Any]) -> dict:
    # Staged units enforce unique item IDs across part types. A previously
    # missing item stays missing when a selector later drops its entire unit.
    return {
        ("required" if context.get("stages") and issue.get("item_id") else issue["type"],
         issue.get("item_id")): issue
        for issue in _context_findings(context)
    }


def compare_integrity(
    baseline: dict[str, Any] | None,
    current: dict[str, Any] | None,
    *,
    require_integrity: bool = False,
) -> dict[str, Any]:
    """Match by captured unit and stage. Missing capture can never resolve a loss."""
    before, after = _captured_units(baseline), _captured_units(current)
    unknown = integrity_unknown(baseline) or integrity_unknown(current)
    # The denominator belongs to the reviewed trace. Losing a whole unit or
    # removing its declarations must never shrink it on the candidate side.
    expected = sum(c["required_items"] for group in before.values() for c in group.values())
    assessed = retained = 0
    baseline_retained = sum(c["retained_items"] for group in before.values() for c in group.values())
    baseline_assessed = sum(c["assessed_items"] for group in before.values() for c in group.values())
    unmatched = []
    new: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []
    for key, previous in before.items():
        candidates = after.get(key, {})
        # A unique source/stage survives generated chunk IDs. Sibling
        # selections require stable IDs. Never join them by list position.
        if len(previous) == len(candidates) == 1:
            pairs = [(next(iter(previous.values())), next(iter(candidates.values())))]
        elif previous.keys() == candidates.keys():
            pairs = [(previous[k], candidates[k]) for k in previous]
        else:
            pairs = []
        if not pairs:
            reason = "missing_capture" if not candidates else "ambiguous_selection"
        elif any(a["contract_digest"] != b["contract_digest"] for a, b in pairs):
            reason = "source_or_requirements_changed"
        else:
            for left, right in pairs:
                assessed += right["assessed_items"]
                retained += right["retained_items"]
                old = _issues_by_item(left)
                now = _issues_by_item(right)
                new.extend(issue for item, issue in now.items() if item not in old)
                for item, issue in old.items():
                    if item in now or (SELECTED_TEXT_NOT_IN_SOURCE, None) in now:
                        continue
                    if right.get("stages") and right["assessed_items"] < right["required_items"]:
                        continue
                    if item[0] == LINKED_PART_DROPPED and right["assessed_items"] < right["required_items"]:
                        continue
                    resolved.append(issue)
            continue
        unmatched.append({"source_unit_id": key[0], "transformation": key[1], "reason": reason})

    if require_integrity and (not expected or min(assessed, baseline_assessed) < expected):
        unknown = True
    return {
        "requirements": {
            "expected": expected,
            "baseline_assessed": baseline_assessed,
            "baseline_retained": baseline_retained,
            "assessed": assessed,
            "retained": retained,
        },
        "baseline_status": (baseline or {}).get("status", "not_captured"),
        "capture_gaps": (current or {}).get("capture_gaps", []),
        "current_status": (current or {}).get("status", "not_captured"),
        "unknown": unknown or bool(unmatched) or bool(after.keys() - before.keys()),
        "coverage_regressed": current is not None and bool(unmatched),
        "unmatched_baseline": unmatched,
        "current_issues": integrity_findings(current),
        "new_issues": new,
        "resolved_issues": resolved,
    }


def _assess_context(context: TraceContext) -> dict[str, Any]:
    raw = context.metadata.get(EVIDENCE_METADATA_KEY)
    if raw is None:
        return {
            "selected_context_id": context.id,
            "capture_status": "not_captured",
            "reason": "No contexttrace_evidence lineage metadata was captured.",
            "issues": [],
        }
    if not isinstance(raw, dict):
        return _invalid_context(context.id, "contexttrace_evidence must be an object.")
    # Early 1.3 fixtures omitted the version. Reject explicit unknown versions.
    if raw.get("schema_version", "1.0") != "1.0":
        return _invalid_context(context.id, "Unsupported evidence lineage schema_version.")
    try:
        source_unit_id = _required_text(raw.get("source_unit_id"), "source_unit_id")
        source_text = _required_text(raw.get("source_text"), "source_text")
        transformation = (
            _required_text(raw["transformation"], "transformation")
            if "transformation" in raw
            else None
        )
        linked_parts = _parts(raw.get("linked_parts", []), source_text, "linked_parts")
        material_spans = _parts(raw.get("material_spans", []), source_text, "material_spans")
    except ValueError as exc:
        return _invalid_context(context.id, str(exc))

    selected = _normalize(context.text)
    source = _normalize(source_text)
    if not selected or selected == "[chunk text redacted]":
        return _invalid_context(context.id, "Selected text is absent or redacted.")
    if any("start" in item for item in linked_parts + material_spans):
        return _invalid_context(context.id, "Exact offsets require stage capture.")

    required_links = sum(part["required"] for part in linked_parts)
    required_spans = sum(span["required"] for span in material_spans)
    assessed = 0
    issues: list[dict[str, Any]] = []
    if selected not in source:
        issues.append(
            _issue(
                issue_type=SELECTED_TEXT_NOT_IN_SOURCE,
                severity="high",
                context_id=context.id,
                source_unit_id=source_unit_id,
                observed="Selected text is not a normalized verbatim span of the captured source unit.",
            )
        )
    else:
        present_parts = [
            part
            for part in linked_parts
            if part["required"] and _normalize(part["text"]) in selected
        ]
        assessed = required_spans + (required_links if present_parts else 0)
        for part in linked_parts:
            if not part["required"] or _normalize(part["text"]) in selected:
                continue
            if present_parts:
                issues.append(
                    _issue(
                        issue_type=LINKED_PART_DROPPED,
                        severity="high",
                        context_id=context.id,
                        source_unit_id=source_unit_id,
                        observed="A required linked part is present in the source unit but absent from the selected text.",
                        item=part,
                    )
                )
        for span in material_spans:
            if span["required"] and _normalize(span["text"]) not in selected:
                issues.append(
                    _issue(
                        issue_type=MATERIAL_SPAN_DROPPED,
                        severity="high",
                        context_id=context.id,
                        source_unit_id=source_unit_id,
                        observed="A declared material span is present in the source unit but absent from the selected text.",
                        item=span,
                    )
                )
        if not present_parts and any(part["required"] for part in linked_parts) and not issues:
            # No retained part anchors the link, so a partial-link diagnosis
            # cannot be made and a previous loss cannot be considered fixed.
            return {
                "selected_context_id": context.id,
                "capture_status": "unanchored_link",
                "reason": "The selection contains no required part of the linked unit.",
                "issues": [],
            }

    return {
        "selected_context_id": context.id,
        "source_unit_id": source_unit_id,
        "transformation": transformation,
        "contract_digest": _contract_digest(source, linked_parts, material_spans),
        "required_items": required_spans + required_links,
        "assessed_items": assessed,
        "retained_items": assessed - sum("item_id" in issue for issue in issues),
        "capture_status": "captured",
        "issues": issues,
    }


def _contract_digest(source: str, links: list[dict], spans: list[dict]) -> str:
    # Incidental ordering and chunk IDs can change between captures. A revised
    # source or changed required items, however, need a new reviewed baseline.
    required = sorted(
        (kind, item["id"], item["role"], _normalize(item["text"]))
        + ((item["start"],) if "start" in item else ())
        for kind, items in (("linked", links), ("span", spans))
        for item in items
        if item["required"]
    )
    encoded = json.dumps([source, required], separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _parts(value: Any, source_text: str, field: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("%s must be a list." % field)
    return _build_parts(value, source_text, field)


def _build_parts(
    values: Iterable[dict[str, Any]], source_text: str, field: str
) -> list[dict[str, Any]]:
    parts = [_part(value, index, field) for index, value in enumerate(values)]
    if len({part["id"] for part in parts}) != len(parts):
        raise ValueError("%s must have unique IDs." % field)
    source = _normalize(source_text)
    for index, part in enumerate(parts):
        if _normalize(part["text"]) not in source:
            raise ValueError("%s[%s].text must be present in source_text." % (field, index))
        if "start" in part and not source_text.startswith(part["text"], part["start"]):
            raise ValueError("A declared source offset does not match the required text.")
    return parts


def _part(value: Any, index: int, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("%s[%s] must be an object." % (field, index))
    required = value.get("required", True)
    if not isinstance(required, bool):
        raise ValueError("%s[%s].required must be a boolean." % (field, index))
    part = {
        "id": _required_text(value.get("id"), "%s[%s].id" % (field, index)),
        "role": _required_text(value.get("role"), "%s[%s].role" % (field, index)),
        "text": _required_text(value.get("text"), "%s[%s].text" % (field, index)),
        "required": required,
    }
    if "start" in value:
        start = value["start"]
        if type(start) is not int or start < 0:
            raise ValueError("Source offsets must be non-negative integers.")
        part["start"] = start
    return part


def _issue(
    *,
    issue_type: str,
    severity: str,
    context_id: str | None,
    source_unit_id: str,
    observed: str,
    item: dict[str, Any] | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "type": issue_type,
        "status": "observed",
        "severity": severity,
        "selected_context_id": context_id,
        "source_unit_id": source_unit_id,
        "observed": observed,
    }
    if item is not None:
        result.update(
            {
                "item_id": item["id"],
                "item_role": item["role"],
                "missing_text": item["text"],
            }
        )
    return result


def _invalid_context(context_id: str, reason: str) -> dict[str, Any]:
    return {
        "selected_context_id": context_id,
        "capture_status": INVALID_LINEAGE,
        "reason": reason,
        "issues": [],
    }


def _required_text(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError("%s must be a non-empty string." % field)
    text = value.strip()
    if not text:
        raise ValueError("%s must be a non-empty string." % field)
    return text


def _normalize(value: str) -> str:
    text = unicodedata.normalize("NFKC", value)
    text = text.translate(str.maketrans("“”‘’", "\"\"''"))
    return re.sub(r"\s+", " ", text).strip().casefold()
