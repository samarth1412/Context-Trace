"""Exercise the same reviewed requirements through saved traces and live replay."""

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import jsonschema
import pytest

from contexttrace import load_json_schema
from contexttrace.cli import main
from contexttrace.verify.ci import compare_for_ci, render_ci_summary
from contexttrace.verify.runner import verify_trace
from contexttrace.verify.schema import VerificationInputError, load_trace
from contexttrace.verify.suite import (
    add_trace_files_to_suite,
    create_suite_from_trace_files,
    load_suite_file,
    run_suite,
    suite_failures,
)

DEMO = Path(__file__).resolve().parents[3] / "examples" / "evidence_ci"
BASE = DEMO / "baseline.json"


@pytest.fixture(autouse=True)
def isolate_command_files(monkeypatch):
    # The test runner itself may be in a GitHub Actions job.
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)


def baseline():
    return json.loads(BASE.read_text(encoding="utf-8"))


def broken():
    trace = baseline()
    trace["contexts"][0]["text"] = trace["answer"]
    return trace


def write(tmp_path, payload, filename="candidate.json"):
    path = tmp_path / filename
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def replay(suite, payload):
    return run_suite(suite, endpoint="https://example.invalid", caller=lambda *_: payload)


def test_redacted_cli_contract_matches_github_summary(tmp_path, monkeypatch, capsys):
    summary = tmp_path / "summary.md"
    outputs = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("GITHUB_OUTPUT", str(outputs))
    assert main(["compare", str(BASE), write(tmp_path, broken()), "--ci", "--json", "--show-ids"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result == json.loads((DEMO / "results/regression.json").read_text(encoding="utf-8"))
    assert summary.read_text(encoding="utf-8") == render_ci_summary(result)
    assert "67% (2/3)" in summary.read_text(encoding="utf-8")
    assert outputs.read_text().splitlines() == [
        "status=block",
        "new_losses=1",
        "resolved_losses=0",
        "unknown=false",
    ]


def test_no_unreviewed_ids_or_text_in_ci(tmp_path):
    trace = broken()
    trace["metadata"]["untrusted_field"] = "CANDIDATE_ONLY"
    trace["contexts"][0]["id"] = "PRIVATE_CHUNK"
    trace["citations"][0]["source_id"] = "PRIVATE_CHUNK"
    path = write(tmp_path, trace)
    for public in (True, False):
        report = compare_for_ci(BASE, path, show_ids=public)
        output = json.dumps(report) + render_ci_summary(report)
        for marker in (
            "CANDIDATE_ONLY",
            "PRIVATE_CHUNK",
            trace["answer"],
            trace["query"],
            "item is unused",
            str(tmp_path),
        ):
            assert marker not in output
        assert ("unused_condition" in output) == public
        assert ("atlas_returns_policy" in output) == public
    trace["contexts"][0]["metadata"]["contexttrace_evidence"]["material_spans"][-1]["id"] = (
        "`\n::error::PRIVATE"
    )
    full = deepcopy(trace)
    full["contexts"][0]["text"] = baseline()["contexts"][0]["text"]
    unsafe = write(tmp_path, trace)
    report = compare_for_ci(write(tmp_path, full, "unsafe.json"), unsafe, show_ids=True)
    assert report["new_losses"] == 1
    assert "PRIVATE" not in str(report) + render_ci_summary(report)


def test_existing_loss_repair_and_claim_regression_are_independent(tmp_path):
    bad = write(tmp_path, broken())
    assert compare_for_ci(bad, bad)["status"] == "warn"
    assert compare_for_ci(bad, bad, fail_on=("evidence_integrity",))["status"] == "block"
    fixed = compare_for_ci(bad, BASE)
    assert fixed["resolved_losses"] == 1 and fixed["status"] == "pass"
    trace = baseline()
    trace["answer"] = "Atlas accepts returns within 90 days."
    trace.pop("citations")
    result = compare_for_ci(bad, write(tmp_path, trace, "wrong.json"))
    assert result["claim_regression"] and result["status"] == "block"
    assert result["resolved_losses"] == 1


@pytest.mark.parametrize(
    "change", ["source", "declaration", "version", "metadata", "empty", "extra", "duplicates"]
)
def test_incomplete_capture_does_not_change_denominator(tmp_path, change):
    trace = baseline()
    context = trace["contexts"][0]
    lineage = context["metadata"]["contexttrace_evidence"]
    if change == "source":
        lineage["source_text"] += " New version."
    elif change == "declaration":
        lineage["material_spans"].pop()
    elif change == "version":
        lineage["schema_version"] = "99"
    elif change == "metadata":
        context.pop("metadata")
    elif change == "empty":
        trace["contexts"] = []
    elif change == "extra":
        trace["contexts"].append({"id": "extra", "text": "An uncaptured context."})
    else:
        trace["contexts"].append(deepcopy(context))
    path = write(tmp_path, trace)
    report = compare_for_ci(BASE, path)
    assert report["status"] == "block" and report["unknown"]
    assert report["new_losses"] == report["resolved_losses"] == 0
    assert report["requirements"]["expected"] == 3
    assert report["requirements"]["assessed"] == (3 if change == "extra" else 0)
    assert compare_for_ci(BASE, path, report_only=True)["status"] == "warn"
    suite = create_suite_from_trace_files([str(BASE)], require_integrity=True)
    result = replay(suite, trace)
    assert result["summary"]["failed"] == 1
    assert (
        result["cases"][0]["comparison"]["evidence_integrity"]["requirements"] == report["requirements"]
    )
    assert suite_failures(result, ("unsupported",))


def test_verdict_only_or_zero_requirements_never_claim_full_retention(tmp_path):
    trace = baseline()
    verdict = verify_trace(load_trace(trace))
    verdict["evidence_integrity"] = {"status": "complete"}
    report = compare_for_ci(BASE, write(tmp_path, verdict))
    assert report["unknown"] and report["status"] == "block"
    trace["contexts"][0]["metadata"]["contexttrace_evidence"].pop("material_spans")
    empty = write(tmp_path, trace)
    report = compare_for_ci(empty, empty)
    assert report["unknown"] and "Cannot assess" in render_ci_summary(report)
    with pytest.raises(VerificationInputError, match="required item"):
        create_suite_from_trace_files([empty], require_integrity=True)


def test_strict_suite_round_trip_and_add(tmp_path):
    path = str(tmp_path / "suite.json")
    assert main(["suite", "create", str(BASE), "--require-integrity", "--out", path]) == 0
    suite = load_suite_file(path)
    jsonschema.validate(suite, load_json_schema("IntegritySuiteV03"))
    assert suite["schema_version"] == "0.3"
    assert replay(suite, baseline())["summary"]["passed"] == 1
    failed = replay(suite, broken())
    assert failed["summary"]["new_evidence_losses"] == 1
    assert suite_failures(failed, ())
    added = add_trace_files_to_suite(suite, [str(BASE)])["suite"]
    assert added["schema_version"] == "0.3" and len(added["cases"]) == 2
    invalid = baseline()
    invalid["contexts"] = []
    with pytest.raises(VerificationInputError):
        add_trace_files_to_suite(suite, [write(tmp_path, invalid)])
    for version in ("0.1", "0.2", "0.4"):
        with pytest.raises(VerificationInputError):
            replay(dict(suite, schema_version=version), baseline())
    suite.pop("verifier")
    with pytest.raises(VerificationInputError):
        replay(suite, baseline())


@pytest.mark.parametrize("failure", ["file", "malformed", "rule", "version", "query", "case"])
def test_errors_fail_even_in_report_only_and_hide_diagnostics(tmp_path, failure, capsys):
    trace = baseline()
    options = ["--ci", "--json", "--report-only"]
    if failure == "rule":
        options.extend(["--fail-on", "PRIVATE_RULE"])
    elif failure == "version":
        trace["schema_version"] = "99"
    elif failure == "query":
        trace["query"] = "PRIVATE_OTHER_QUERY"
    elif failure == "case":
        trace["metadata"]["case_id"] = "PRIVATE_CASE"
    path = write(tmp_path, trace)
    if failure == "file":
        path = str(tmp_path / "PRIVATE_MISSING")
    elif failure == "malformed":
        Path(path).write_text("PRIVATE_INVALID_JSON")
    assert main(["compare", str(BASE), path, *options]) == 2
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"schema_version": "1.0", "status": "error"}
    assert "PRIVATE" not in captured.out + captured.err


def test_cli_advisory_and_html_exclusion(tmp_path):
    args = ["compare", str(BASE), write(tmp_path, broken())]
    assert main([*args, "--ci", "--report-only"]) == 0
    assert main([*args, "--ci", "--fail-on", "new_unsupported"]) == 0
    assert main([*args, "--ci", "--fail-on", "new_evidence_loss"]) == 1
    assert main([*args, "--ci", "--report"]) == 2
    assert main([*args, "--show-ids"]) == 2


@pytest.mark.parametrize(
    "scenario,args,code",
    [
        ("regression", ["--sentences", "1"], 1),
        ("fixed", [], 0),
        ("missing-capture", ["--without-lineage"], 1),
    ],
)
def test_regenerate_demo_and_match_action_summary(scenario, args, code, tmp_path, capsys):
    candidate = subprocess.check_output(
        [sys.executable, "-I", str(DEMO / "pipeline.py"), *args], cwd=tmp_path
    )
    path = write(tmp_path, json.loads(candidate))
    assert main(["compare", str(BASE), path, "--ci", "--show-ids"]) == code
    expected = DEMO / "results" / f"{scenario}.md"
    assert capsys.readouterr().out.rstrip() == expected.read_text(encoding="utf-8").rstrip()
