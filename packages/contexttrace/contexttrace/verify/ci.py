"""A small, allowlisted public projection of the private trace comparison."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from contexttrace.contracts import EVIDENCE_CHECK_SCHEMA_VERSION
from contexttrace.evidence_integrity import INTEGRITY_FIXES, SELECTED_TEXT_NOT_IN_SOURCE
from contexttrace.verify.compare import compare_failures, compare_trace_files
from contexttrace.verify.preservation import Classifier, local_classifier, review_preservation

DEFAULT_GATES = ("any_regression", "unknown_integrity")
REASONS = {
    "missing_capture": "Restore the source and stage capture, then regenerate the trace.",
    "ambiguous_selection": "Give sibling selections stable IDs at this stage.",
    "source_or_requirements_changed": "Review the revised source and required items before updating the baseline.",
    "no_requirements": "Capture the source and declare required spans or linked parts in the baseline.",
    "incomplete_capture": "Check both traces for missing, invalid or incomparable lineage.",
}


def _label(value: object, show_ids: bool) -> str:
    if show_ids and isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}", value):
        return value
    return "—"


def compare_for_ci(
    baseline_path: str | Path,
    candidate_path: str | Path,
    *,
    fail_on: tuple[str, ...] = (),
    report_only: bool = False,
    show_ids: bool = False,
    classifier: Classifier | None = None,
    allow_paraphrases: bool = False,
) -> dict[str, Any]:
    """Run the local verifier. Never pass raw snapshots to the renderer."""
    result = compare_trace_files(baseline_path, candidate_path, require_integrity=True)
    return project_ci(result, fail_on=fail_on, report_only=report_only, show_ids=show_ids,
                      classifier=classifier, allow_paraphrases=allow_paraphrases)


def project_ci(
    result: dict[str, Any], *, fail_on: tuple[str, ...] = (), report_only: bool = False,
    show_ids: bool = False, classifier: Classifier | None = None, allow_paraphrases: bool = False,
) -> dict[str, Any]:
    if allow_paraphrases and (classifier is None or fail_on):
        raise ValueError("Paraphrase allowances require local review and the default gates.")
    summary = result["summary"]
    if not all(0 <= summary[key] <= 1 for key in ("support_rate_before", "support_rate_after")):
        raise ValueError("Invalid support rate.")
    diff = result["evidence_integrity"]
    requirements = diff["requirements"]
    rules = fail_on or DEFAULT_GATES
    failures = compare_failures(result, rules)
    if any(message.startswith("unknown --fail-on") for message in failures):
        raise ValueError("Invalid comparison rule.")
    findings = []
    # Only matched contracts and baseline omissions have reviewed names.
    # Candidate-only metadata and generated chunk IDs never reach CI.
    for kind, key in (
        ("new", "new_issues"),
        ("resolved", "resolved_issues"),
        ("unknown", "unmatched_baseline"),
    ):
        for issue in diff[key]:
            code = issue["reason"] if kind == "unknown" else issue["type"]
            findings.append(
                {
                    "change": kind,
                    "code": code,
                    "stage": _label(issue.get("transformation"), show_ids),
                    "source": _label(issue["source_unit_id"], show_ids),
                    "item": _label(issue.get("item_id"), show_ids),
                    "role": _label(issue.get("item_role"), show_ids),
                }
            )
            if "after_stage" in issue:
                findings[-1]["after_stage"] = _label(issue["after_stage"], show_ids)
                findings[-1]["through_stage"] = _label(issue["through_stage"], show_ids)
    if diff["unknown"] and not diff["unmatched_baseline"]:
        code = "incomplete_capture" if requirements["expected"] else "no_requirements"
        findings.append({"change": "unknown", "code": code})
    warning = bool(diff["unknown"] or diff["current_issues"] or summary["regression"] or failures)
    report: dict[str, Any] = {
        "schema_version": EVIDENCE_CHECK_SCHEMA_VERSION,
        "status": "block" if failures and not report_only else "warn" if warning else "pass",
        "report_only": report_only,
        "case": _label(result["baseline"]["metadata"].get("case_id"), show_ids),
        "failures": failures,
        "claim_regression": summary["claim_regression"],
        "answer_support": {
            "before": summary["support_rate_before"],
            "after": summary["support_rate_after"],
        },
        "requirements": requirements,
        "unknown": diff["unknown"],
        "new_losses": len(diff["new_issues"]),
        "current_issues": len(diff["current_issues"]),
        "resolved_losses": len(diff["resolved_issues"]),
        "findings": findings,
    }
    if classifier is not None:
        review = review_preservation(result, classifier)
        report["semantic_review"] = review
        if allow_paraphrases and review["decision"] == "likely_equivalent":
            report["status"] = "warn"
            review["advisory"] = True
    return report


def _retention(count: int, assessed: int, expected: int) -> str:
    if not expected or assessed != expected:
        return "Cannot assess"
    return f"{count / expected:.0%} ({count}/{expected})"


def render_ci_summary(report: dict[str, Any]) -> str:
    """Bound the GitHub summary independently of the number of selections."""
    if report["status"] == "error":
        return (
            "## ContextTrace · ERROR\n\n"
            "Comparison could not run. Check the base revision, trace files, matching queries "
            "and comparison rules. Run `contexttrace compare` locally for details.\n"
        )
    items = report["requirements"]
    expected = items["expected"]
    before = _retention(items["baseline_retained"], items["baseline_assessed"], expected)
    after = _retention(items["retained"], items["assessed"], expected)
    support = report["answer_support"]
    if report["new_losses"]:
        heading = "Evidence regression detected"
        if all(f["code"] == SELECTED_TEXT_NOT_IN_SOURCE for f in report["findings"] if f["change"] == "new"):
            heading = {
                "likely_equivalent": "Verbatim mismatch · likely paraphrase",
                "contradiction": "Verbatim mismatch · possible contradiction",
            }.get(report.get("semantic_review", {}).get("decision"), "Verbatim mismatch · semantic impact unknown")
    elif report["unknown"]:
        heading = "Cannot assess all evidence"
    elif report["claim_regression"]:
        heading = "Answer regression detected"
    elif report["current_issues"]:
        heading = "Review existing evidence issues"
    else:
        heading = "Evidence restored" if report["resolved_losses"] else "Checks passed"
    lines = [f"## ContextTrace · {report['status'].upper()} · {heading}", ""]
    if report["case"] != "—":
        lines.extend([f"Case `{report['case']}`", ""])
    if report["report_only"]:
        lines.extend(["Report only. Policy failures are advisory.", ""])
    review = report.get("semantic_review", {})
    if review and review["decision"] != "ineligible":
        lines.extend(["**Local semantic review** · " + review["decision"].replace("_", " "), ""])
        if review.get("advisory"):
            lines.extend(["Paraphrase allowance applied. Verbatim coverage remains unknown.", ""])
    lines.extend(
        [
            "| Check | Baseline | Candidate |",
            "| --- | ---: | ---: |",
            f"| Answer support | {support['before']:.0%} | {support['after']:.0%} |",
            f"| Required evidence retained | {before} | {after} |",
            f"| Requirements assessed | {items['baseline_assessed']}/{expected} | {items['assessed']}/{expected} |",
            "",
            f"**{report['new_losses']} new** · {report['current_issues']} current · {report['resolved_losses']} resolved",
            "",
        ]
    )
    if report["findings"]:
        lines.extend(
            [
                "| Change | Captured stage | Source | Required item | Finding |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for finding in report["findings"][:20]:
            change = {"new": "New · High", "resolved": "Resolved", "unknown": "Unknown"}[
                finding["change"]
            ]
            stage, source, item, role = (
                finding.get(k, "—") for k in ("stage", "source", "item", "role")
            )
            if "after_stage" in finding:
                stage = f"{finding['after_stage']} → {finding['through_stage']} (interval)"
            label = f"`{item}` ({role})" if role != "—" else f"`{item}`"
            lines.append(f"| {change} | `{stage}` | `{source}` | {label} | `{finding['code']}` |")
        if len(report["findings"]) > 20:
            lines.extend(
                ["", "Showing the first 20 findings. See the local comparison for all findings."]
            )
        lines.append("")
    for failure in report["failures"]:
        lines.append(f"- {failure.capitalize()}.")
    actions = dict.fromkeys(f["code"] for f in report["findings"] if f["change"] != "resolved")
    for code in actions:
        if code == "material_span_dropped" and any(
            f.get("role") == "condition" and f["code"] == code and f["change"] == "new"
            for f in report["findings"]
        ):
            lines.append("- Keep the complete condition with the policy when shortening this source.")
        else:
            lines.append(f"- {REASONS.get(code) or INTEGRITY_FIXES[code]}")
    if report["claim_regression"]:
        lines.append("- Inspect changed claims and citations in the local comparison.")
    if report["current_issues"] and not report["new_losses"]:
        lines.append("- Review existing findings with `contexttrace repair candidate.json` locally.")
    if report["status"] != "pass":
        lines.extend(
            [
                "",
                "Regenerate the candidate from the application and rerun this check against the same baseline.",
            ]
        )
    return "\n".join(lines) + "\n"


def run_ci(
    baseline_path: str,
    candidate_path: str,
    *,
    fail_on: tuple[str, ...],
    report_only: bool,
    show_ids: bool,
    json_output: bool,
    semantic_model: str | None = None,
    allow_paraphrases: bool = False,
) -> int:
    try:
        report = compare_for_ci(
            baseline_path,
            candidate_path,
            fail_on=fail_on,
            report_only=report_only,
            show_ids=show_ids,
            classifier=local_classifier(semantic_model) if semantic_model else None,
            allow_paraphrases=allow_paraphrases,
        )
        markdown = render_ci_summary(report)
    except (ValueError, OSError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        # Parser and validation exceptions can contain excerpts, paths or IDs.
        report = {"schema_version": EVIDENCE_CHECK_SCHEMA_VERSION, "status": "error"}
        markdown = render_ci_summary(report)

    print(
        json.dumps(report, indent=2, allow_nan=False) if json_output else markdown,
        end="\n" if json_output else "",
    )
    try:
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
                out.write(markdown)
        if os.environ.get("GITHUB_OUTPUT"):
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
                for key in ("status", "new_losses", "resolved_losses", "unknown"):
                    if key in report:
                        print(f"{key}={str(report[key]).lower()}", file=out)
    except OSError:
        return 2
    return {"pass": 0, "warn": 0, "block": 1, "error": 2}[report["status"]]
