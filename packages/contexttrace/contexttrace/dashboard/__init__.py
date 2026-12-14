"""Self-contained comparison dashboards for synthetic demos and private traces."""

from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Any

from contexttrace._version import __version__
from contexttrace.evidence_integrity import EVIDENCE_METADATA_KEY as KEY, audit_evidence_integrity
from contexttrace.stages import STAGE_VERSION
from contexttrace.verify.ci import project_ci
from contexttrace.verify.compare import compare_verifications
from contexttrace.verify.preservation import Classifier, local_classifier
from contexttrace.verify.runner import verify_trace
from contexttrace.verify.schema import RAGTrace, VerificationInputError, load_trace_file
from contexttrace.contracts import TRACE_SCHEMA_VERSION


def _asset(name: str) -> str:
    return files(__package__).joinpath(name).read_text(encoding="utf-8")


def _inventory(trace: RAGTrace, audit: dict) -> tuple[list[dict], list[dict]]:
    """Project only reviewed sources and captured selections, excluding arbitrary metadata."""
    record = trace.metadata.get(KEY)
    units = audit["contexts"]
    if not units or any(u["capture_status"] != "captured" for u in units):
        return [], []
    if isinstance(record, dict) and record.get("schema_version") == STAGE_VERSION:
        return record["sources"], record["stages"]
    # Single-selection traces have one output per source. Multiple siblings
    # lack the group semantics of staged traces, so never merge them by ID.
    sources = [context.metadata[KEY] for context in trace.contexts]
    if len({s["source_unit_id"] for s in sources}) != len(sources):
        return [], []
    names = {u.get("transformation") for u in units}
    stage = (next(iter(names)) if len(names) == 1 else None) or "selection"
    return sources, [
        {
            "name": stage,
            "complete": True,
            "outputs": [
                {"source_unit_id": u["source_unit_id"], "text": ctx.text}
                for u, ctx in zip(units, trace.contexts)
            ],
        }
    ]


def _side(trace: RAGTrace, audit: dict, items: list[dict], unmatched: set[str]) -> dict:
    sources, stages = _inventory(trace, audit)
    units = {u["source_unit_id"]: u for u in audit["contexts"] if u["capture_status"] == "captured"}
    snapshots = [
        {
            "name": "source",
            "complete": True,
            "outputs": [
                {"source_unit_id": s["source_unit_id"], "text": s["source_text"]} for s in sources
            ],
        },
        *stages,
    ]
    columns = []
    for index, stage in enumerate(snapshots):
        order = []
        fragments: dict[str, list[str]] = {}
        for fragment in stage.get("outputs") or []:
            unit = fragment["source_unit_id"].strip()
            if unit not in fragments:
                order.append(unit)
            fragments.setdefault(unit, []).append(fragment["text"])
        states = []
        for item in items:
            unit = item["unit"]
            assessment = units.get(unit)
            if not assessment or not stages or unit in unmatched or not stage["complete"]:
                state = "unknown"
            elif index == 0:
                state = "present"
            elif assessment.get("stages"):
                step = assessment["stages"][index - 1]
                if step["status"] != "captured":
                    state = "unknown"
                else:
                    state = "missing" if item["id"] in step["missing"] else "present"
            elif assessment["assessed_items"] != assessment["required_items"]:
                state = "unknown"
            else:
                lost = {(issue["type"], issue.get("item_id")) for issue in assessment["issues"]}
                state = "missing" if (item["kind"], item["id"]) in lost else "present"
            states.append(state)
        columns.append(
            {
                "name": stage["name"],
                "complete": stage["complete"],
                "states": states,
                "order": order,
                "fragments": fragments,
            }
        )
    return {"answer": trace.answer, "columns": columns if stages else []}


def comparison(
    baseline: RAGTrace,
    candidate: RAGTrace,
    *,
    title: str,
    classifier: Classifier | None = None,
    allow_paraphrases: bool = False,
) -> dict[str, Any]:
    if any(t.schema_version != TRACE_SCHEMA_VERSION for t in (baseline, candidate)):
        raise VerificationInputError("Unsupported trace version.")
    before, after = (audit_evidence_integrity(t) for t in (baseline, candidate))
    diff = compare_verifications(
        verify_trace(baseline),
        verify_trace(candidate),
        baseline_integrity=before,
        current_integrity=after,
        require_integrity=True,
    )
    report = project_ci(diff, classifier=classifier, allow_paraphrases=allow_paraphrases)
    sources, _ = _inventory(baseline, before)
    items = []
    for source in sources:
        for field, kind in (
            ("linked_parts", "linked_part_dropped"),
            ("material_spans", "material_span_dropped"),
        ):
            for item in source.get(field, []):
                if item.get("required", True):
                    items.append(
                        {
                            "unit": source["source_unit_id"].strip(),
                            "kind": kind,
                            **{k: item[k].strip() for k in ("id", "role", "text")},
                        }
                    )
    integrity = diff["evidence_integrity"]
    unmatched = {u["source_unit_id"] for u in integrity["unmatched_baseline"]}
    losses = integrity["new_issues"]
    return {
        "title": title,
        "query": baseline.query,
        "report": report,
        "items": items,
        "baseline": _side(baseline, before, items, set()),
        "candidate": _side(candidate, after, items, unmatched),
        "issues": [
            {
                k: loss.get(k)
                for k in (
                    "type",
                    "source_unit_id",
                    "item_id",
                    "transformation",
                    "after_stage",
                    "through_stage",
                )
            }
            for loss in losses
        ],
    }


def render_dashboard(runs: list[dict], *, demo: bool = False) -> str:
    if not runs:
        raise ValueError("Provide at least one comparison.")
    data = json.dumps(
        {"demo": demo, "version": __version__, "runs": runs}, separators=(",", ":"), allow_nan=False
    )
    # Insert the inert JSON last. Never let trace strings terminate the script tag.
    safe = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (
        _asset("index.html")
        .replace("/* STYLES */", _asset("style.css"))
        .replace("/* APP */", _asset("app.js"))
        .replace("/* DATA */", safe)
    )


def generate_dashboard(
    output: Path,
    paths: tuple[str, ...] = (),
    *,
    demo: bool = False,
    semantic_model: str | None = None,
    allow_paraphrases: bool = False,
) -> None:
    if output.suffix.lower() not in {".htm", ".html"}:
        raise ValueError("Choose an HTML output file.")
    if demo:
        if paths or semantic_model or allow_paraphrases:
            raise ValueError("The bundled demo uses synthetic traces and recorded review scores.")
        runs = json.loads(_asset("demo.json"))
    else:
        if len(paths) < 2:
            raise ValueError("Provide a baseline and at least one candidate trace, or use --demo.")
        if allow_paraphrases and not semantic_model:
            raise ValueError("--allow-paraphrases requires --semantic-model.")
        if output.resolve() in {Path(p).resolve() for p in paths}:
            raise ValueError("Choose an output path separate from the traces.")
        classifier = local_classifier(semantic_model) if semantic_model else None
        baseline = load_trace_file(paths[0])
        runs = [
            comparison(
                baseline,
                load_trace_file(path),
                title=Path(path).stem,
                classifier=classifier,
                allow_paraphrases=allow_paraphrases,
            )
            for path in paths[1:]
        ]
    page = render_dashboard(runs, demo=demo)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
