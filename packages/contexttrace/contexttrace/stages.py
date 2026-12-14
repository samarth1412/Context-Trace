"""Check complete selection snapshots against the original source inventory."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from contexttrace.evidence_integrity import (
    EVIDENCE_METADATA_KEY,
    LINKED_PART_DROPPED,
    MATERIAL_SPAN_DROPPED,
    SELECTED_TEXT_NOT_IN_SOURCE,
    SOURCE_UNIT_DROPPED,
    _contract_digest,
    _issue,
    _normalize,
    _parts,
    _required_text,
)
from contexttrace.verify.schema import RAGTrace

STAGE_VERSION = "stages/1.0"
SCOPES = ("unit", "fragment")


def _objects(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("Expected a list of stage capture objects.")
    return value


def _snapshot(stage: dict, sources: dict[str, str]) -> dict[str, list[dict]]:
    if stage.get("complete") is not True:
        raise ValueError("Only a complete snapshot can establish absence.")
    grouped: dict[str, list[dict]] = {source: [] for source in sources}
    for fragment in _objects(stage.get("outputs")):
        unit = _required_text(fragment.get("source_unit_id"), "source_unit_id")
        text = _required_text(fragment.get("text"), "text")
        normalized = _normalize(text)
        if unit not in sources or normalized == "[chunk text redacted]":
            raise ValueError("Missing parent or redacted selection.")
        source = sources[unit]
        start = fragment.get("start")
        if start is not None:
            if type(start) is not int or start < 0 or not source.startswith(text, start):
                raise ValueError("Invalid source offset.")
        else:
            first = source.find(text)
            if first >= 0 and source.find(text, first + 1) == -1:
                start = first
        grouped[unit].append({"text": text, "normalized": normalized, "start": start})
    return grouped


def _contains(fragment: dict, item: dict) -> bool:
    if "start" not in item:
        return _normalize(item["text"]) in fragment["normalized"]
    if fragment["start"] is None:
        if _normalize(item["text"]) in fragment["normalized"]:
            raise ValueError("Repeated or reformatted text requires an exact selection offset.")
        return False
    offset = item["start"] - fragment["start"]
    return offset >= 0 and fragment["text"].startswith(item["text"], offset)


def _assess_unit(
    unit: str, source: str, raw: dict, scope: str, names: list[str], snapshots: list[dict | None]
) -> tuple[dict, list[str]]:
    links = _parts(raw.get("linked_parts", []), source, "linked_parts")
    spans = _parts(raw.get("material_spans", []), source, "material_spans")
    if len({item["id"] for item in links + spans}) != len(links + spans):
        raise ValueError("Item IDs must be unique within a staged source.")
    required = {item["id"]: item for item in links + spans if item["required"]}
    linked = {item["id"] for item in links}
    # Bind the complete declared path, including names of skipped stages.
    contract = [STAGE_VERSION, scope, names, _contract_digest(_normalize(source), links, spans)]
    if any("start" in item for item in required.values()):
        contract.append(source)
    digest = hashlib.sha256(json.dumps(contract, ensure_ascii=True).encode()).hexdigest()
    normalized = _normalize(source)
    history: list[dict[str, Any]] = []
    gaps = []
    # Track the start of the last uninterrupted absence. A later restoration
    # cancels a transient loss, even if a different step then loses it again.
    absent: dict[str, tuple[int, int, bool]] = {}
    previous = -1
    detached = False
    mismatch_start = None
    for index, (name, snapshot) in enumerate(zip(names, snapshots)):
        fragments = None if snapshot is None else snapshot[unit]
        detached = fragments is not None and any(f["normalized"] not in normalized for f in fragments)
        if fragments is None or detached:
            if detached and mismatch_start is None:
                mismatch_start = (previous, index)
            gaps.append(name)
            history.append({"name": name, "status": "mismatch" if detached else "uncaptured"})
            continue
        mismatch_start = None
        missing = []
        for key, item in required.items():
            matches = [_contains(fragment, item) for fragment in fragments]
            retained = bool(matches) and (any(matches) if scope == "unit" else all(matches))
            if retained:
                absent.pop(key, None)
            else:
                missing.append(key)
                absent.setdefault(key, (previous, index, not fragments))
        history.append(
            {"name": name, "status": "captured", "fragments": len(fragments), "missing": missing}
        )
        previous = index

    issues = []
    final_ids = raw.get("final_ids", [])
    context_id = final_ids[0] if len(final_ids) == 1 else None
    if mismatch_start is not None:
        issue = _issue(
            issue_type=SELECTED_TEXT_NOT_IN_SOURCE,
            severity="high",
            context_id=context_id,
            source_unit_id=unit,
            observed="Final text differs from the verbatim source. Semantic impact is unknown.",
        )
        issues.append(_locate(issue, names, *mismatch_start))
    else:
        for key, (left, right, whole) in absent.items():
            code = (
                SOURCE_UNIT_DROPPED
                if whole
                else LINKED_PART_DROPPED
                if key in linked
                else MATERIAL_SPAN_DROPPED
            )
            issue = _issue(
                issue_type=code,
                severity="high",
                context_id=context_id,
                source_unit_id=unit,
                observed="The required source is absent from the selection."
                if whole
                else "A required item is absent under the declared selection scope.",
                item=required[key],
            )
            issues.append(_locate(issue, names, left, right))
    return {
        "selected_context_id": context_id,
        "source_unit_id": unit,
        "transformation": names[-1],
        "contract_digest": digest,
        "capture_status": "captured",
        "stages": history,
        "required_items": len(required),
        "assessed_items": 0 if detached else len(required),
        "retained_items": 0 if detached else len(required) - len(absent),
        "issues": issues,
    }, gaps


def _locate(issue: dict, names: list[str], left: int, right: int) -> dict:
    if right == left + 1:
        return {**issue, "transformation": names[right]}
    return {
        **issue,
        "transformation": None,
        "after_stage": names[left] if left >= 0 else "source",
        "through_stage": names[right],
    }


def assess_stages(trace: RAGTrace) -> tuple[list[dict], list[str]]:
    """Recompute from observations. No precomputed candidate scores are trusted."""
    capture = trace.metadata[EVIDENCE_METADATA_KEY]
    if not isinstance(capture, dict) or capture.get("schema_version") != STAGE_VERSION:
        raise ValueError("Unsupported staged capture version.")
    scope = capture.get("scope")
    if scope not in SCOPES:
        raise ValueError("Invalid selection scope.")
    sources = {}
    contracts = {}
    for raw in _objects(capture.get("sources")):
        unit = _required_text(raw.get("source_unit_id"), "source_unit_id")
        if unit in sources or raw.get("schema_version") != "1.0":
            raise ValueError("Duplicate source or unsupported source version.")
        sources[unit] = _required_text(raw.get("source_text"), "source_text")
        contracts[unit] = {**raw, "final_ids": []}
    stages = _objects(capture.get("stages"))
    names = [_required_text(stage.get("name"), "stage") for stage in stages]
    if not sources or not names or len(set(names)) != len(names) or "source" in names:
        raise ValueError("Capture requires sources and unique stage names.")
    snapshots: list[dict | None] = []
    for stage in stages:
        if stage.get("complete") is False and stage.get("outputs") is None:
            snapshots.append(None)
        else:
            snapshots.append(_snapshot(stage, sources))
    if snapshots[-1] is None:
        raise ValueError("The final selection was not captured.")
    remaining = {ctx.id: ctx for ctx in trace.contexts}
    if len(remaining) != len(trace.contexts) or any(
        EVIDENCE_METADATA_KEY in ctx.metadata for ctx in trace.contexts
    ):
        raise ValueError("Duplicate context IDs or conflicting evidence captures.")
    for fragment in stages[-1]["outputs"]:
        context_id = _required_text(fragment.get("context_id"), "context_id")
        context = remaining.pop(context_id, None)
        if context is None or context.text != fragment["text"]:
            raise ValueError("The final snapshot does not match the supplied contexts.")
        if (
            context.metadata.get("contexttrace_parent", fragment["source_unit_id"])
            != fragment["source_unit_id"]
        ):
            raise ValueError("Final parent links do not match.")
        if context.metadata.get("contexttrace_start", fragment.get("start")) != fragment.get("start"):
            raise ValueError("Final offsets do not match.")
        contracts[fragment["source_unit_id"].strip()]["final_ids"].append(context_id)
    if remaining:
        raise ValueError("Final snapshot is incomplete.")
    units = []
    gaps = []
    for unit, source in sources.items():
        assessment, missing = _assess_unit(unit, source, contracts[unit], scope, names, snapshots)
        units.append(assessment)
        gaps.extend(missing)
    return units, list(dict.fromkeys(gaps))
