"""An unchanged answer must not hide a broken evidence chain."""

import json
from copy import deepcopy

import pytest

from contexttrace import audit_evidence_integrity, build_evidence_lineage, diagnose_payload
from contexttrace.cli import main
from contexttrace.diagnose import diagnose_failures
from contexttrace.repair import build_repair_plan
from contexttrace.verify.compare import compare_failures, compare_trace_files
from contexttrace.verify.compare_report import CompareReportGenerator
from contexttrace.verify.qa import qa_trace
from contexttrace.verify.runner import verify_trace
from contexttrace.verify.schema import load_trace
from contexttrace.verify.suite import create_suite_from_trace_files, run_suite, suite_failures

ANSWER = "Atlas accepts returns within 30 days."
CONDITION = "This applies only when the item is unused."
SOURCE = f"{ANSWER} {CONDITION}"
LOSS = "material_span_dropped"


def case(selected=SOURCE):
    metadata = build_evidence_lineage(
        source_unit_id="returns",
        source_text=SOURCE,
        material_spans=[{"id": "unused", "role": "condition", "text": CONDITION}],
        transformation="truncate",
    )
    return {
        "query": "When are returns accepted?",
        "answer": ANSWER,
        "contexts": [{"id": "chunk", "text": selected, "metadata": metadata}],
    }


def save(tmp_path, payload, name="trace"):
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def lineage(payload):
    return payload["contexts"][0]["metadata"]["contexttrace_evidence"]


def replay(suite, response):
    return run_suite(suite, endpoint="https://example.invalid", caller=lambda *args: response)


def test_diagnose_qa_and_repair_agree_on_observed_loss(tmp_path):
    payload = case(ANSWER)
    path = save(tmp_path, payload)
    diagnosis = diagnose_payload(payload)
    assert diagnosis["summary"]["primary_issue"] == LOSS
    assert diagnosis["summary"]["rag_support_rate"] == 1
    assert diagnosis["findings"][0]["item_id"] == "unused"
    assert diagnosis["findings"][0]["source_unit_id"] == "returns"
    assert diagnosis["findings"][0]["transformation"] == "truncate"
    assert main(["diagnose", path, "--fail-on", "any_issue"]) == 1
    assert main(["diagnose", path, "--fail-on", "evidence_integrity"]) == 1
    assert main(["qa", path, "--fail-on", "evidence_integrity"]) == 1
    assert main(["qa", path, "--fail-on", "unknown_integrity"]) == 0
    assert diagnose_failures(diagnose_payload(case()), (LOSS, "evidence_integrity")) == []
    qa = qa_trace(load_trace(payload))
    assert qa["summary"]["risk_level"] == "high"
    assert qa["summary"]["primary_issue"] == LOSS
    plan = build_repair_plan(path)
    assert plan["primary_root_cause"] == LOSS
    assert plan["evidence_integrity"] == diagnosis["evidence_integrity"]
    assert len([item for item in plan["evidence"] if item["root_cause"] == LOSS]) == 1


@pytest.mark.parametrize("mode", ["lexical", "semantic"])
def test_compare_loss_reversal_and_existing_issue(tmp_path, mode):
    base = save(tmp_path, case(), "base")
    broken = case(ANSWER)
    candidate = save(tmp_path, broken)
    diff = compare_trace_files(base, candidate, mode=mode)
    summary = diff["summary"]
    assert summary["regression"] and summary["new_failures"] == 1
    assert summary["changed_claims"] == 0 and summary["support_rate_delta"] == 0
    assert summary["new_root_causes"] == [LOSS]
    issue = diff["evidence_integrity"]["new_issues"][0]
    assert issue["item_id"] == "unused" and issue["transformation"] == "truncate"
    assert "missing_text" not in issue
    assert LOSS in CompareReportGenerator().render(diff)
    for gate in ("new_evidence_loss", "any_regression", "evidence_integrity"):
        assert main(["compare", base, candidate, "--mode", mode, "--fail-on", gate]) == 1
    reverse = compare_trace_files(candidate, base, mode=mode)
    assert reverse["summary"]["improved"]
    assert reverse["summary"]["resolved_failures"] == 1
    assert not compare_failures(
        reverse, ("new_evidence_loss", "unknown_integrity", "any_regression")
    )
    same = compare_trace_files(candidate, candidate, mode=mode)
    assert not same["summary"]["regression"]
    assert not compare_failures(same, ("new_evidence_loss",))
    assert compare_failures(same, ("evidence_integrity",))


def test_reordered_and_renumbered_chunks_still_match_by_source(tmp_path):
    payload = case()
    second = case()
    lineage(second)["source_unit_id"] = "another"
    second["contexts"][0]["id"] = "other"
    payload["contexts"].extend(second["contexts"])
    base = save(tmp_path, payload, "base")
    payload["contexts"].reverse()
    for index, context in enumerate(payload["contexts"]):
        context["id"] = str(index)
    diff = compare_trace_files(base, save(tmp_path, payload))
    assert not diff["summary"]["regression"]
    assert not diff["evidence_integrity"]["unknown"]
    payload["contexts"][1]["text"] = ANSWER
    diff = compare_trace_files(base, save(tmp_path, payload))
    assert diff["summary"]["new_evidence_losses"] == 1
    assert diff["evidence_integrity"]["new_issues"][0]["source_unit_id"] == "returns"


@pytest.mark.parametrize("verifier", ["semantic_v1_calibrated", "hybrid_v2"])
def test_must_pass_suite_blocks_observed_loss_and_preserves_fixed_case(tmp_path, verifier):
    suite = create_suite_from_trace_files([save(tmp_path, case())], verifier=verifier)
    original = deepcopy(suite)
    assert replay(suite, case())["summary"]["status"] == "passed"
    result = replay(suite, case(ANSWER))
    assert result["summary"]["failed"] == result["summary"]["regressions"] == 1
    assert LOSS in str(result["cases"][0]["failures"])
    assert suite_failures(result, ("evidence_integrity",))
    assert suite_failures(result, ("new_evidence_loss",))
    assert not suite_failures(result, ("unknown_integrity",))
    assert replay(suite, case())["summary"]["status"] == "passed"
    assert original == suite
    already_broken = create_suite_from_trace_files(
        [save(tmp_path, case(ANSWER))], verifier=verifier
    )
    result = replay(already_broken, case(ANSWER))
    assert result["summary"]["failed"] == 1 and result["summary"]["regressions"] == 0


@pytest.mark.parametrize("kind", ["lineage", "declaration", "revised_source", "unit", "empty"])
def test_lost_coverage_is_unknown_and_cannot_resolve_an_issue(tmp_path, kind):
    candidate = case()
    if kind == "lineage":
        candidate["contexts"][0]["metadata"].clear()
    elif kind == "declaration":
        del lineage(candidate)["material_spans"]
    elif kind == "revised_source":
        lineage(candidate)["source_text"] += " Revision."
    elif kind == "unit":
        lineage(candidate)["source_unit_id"] = "other"
    else:
        candidate["contexts"] = []
    base = save(tmp_path, case(ANSWER), "base")
    diff = compare_trace_files(base, save(tmp_path, candidate))
    assert diff["summary"]["resolved_failures"] == 0
    assert not diff["evidence_integrity"]["new_issues"]
    assert compare_failures(diff, ("unknown_integrity",))
    assert compare_failures(diff, ("any_regression",))
    suite = create_suite_from_trace_files([save(tmp_path, case(), "passing")])
    result = replay(suite, candidate)
    assert result["summary"]["failed"] == 1
    assert suite_failures(result, ("unknown_integrity",))
    assert "unknown" in str(result["cases"][0]["failures"]).lower()


def test_old_traces_and_verdict_only_inputs_stay_compatible(tmp_path):
    payload = case()
    payload["contexts"][0]["metadata"] = {}
    path = save(tmp_path, payload)
    assert diagnose_payload(payload)["summary"]["status"] == "passed"
    suite = create_suite_from_trace_files([path])
    assert replay(suite, payload)["summary"]["status"] == "passed"
    verified = save(tmp_path, verify_trace(load_trace(case())), "verified")
    for first, second in [(path, path), (verified, verified), (path, verified)]:
        diff = compare_trace_files(first, second)
        assert not compare_failures(diff, ("any_regression", "evidence_integrity"))
        assert compare_failures(diff, ("unknown_integrity",))


def test_unknown_gate_catches_empty_capture(tmp_path):
    payload = {**case(), "contexts": []}
    path = save(tmp_path, payload)
    assert main(["inspect", path, "--fail-on", "unknown_integrity"]) == 1
    assert main(["inspect", path, "--fail-on", "evidence_integrity"]) == 0
    assert main(["diagnose", path, "--fail-on", "unknown_integrity"]) == 1


def test_sibling_selections_use_stable_ids_or_remain_unknown(tmp_path):
    payload = case()
    sibling = deepcopy(payload["contexts"][0])
    sibling["id"] = "second"
    payload["contexts"].append(sibling)
    base = save(tmp_path, payload, "base")
    payload["contexts"].reverse()
    same = compare_trace_files(base, save(tmp_path, payload))
    assert not same["summary"]["regression"] and not same["evidence_integrity"]["unknown"]
    sibling["id"] = "different"
    diff = compare_trace_files(base, save(tmp_path, payload))
    assert diff["evidence_integrity"]["unknown"]
    assert diff["evidence_integrity"]["unmatched_baseline"][0]["reason"] == "ambiguous_selection"


def test_linked_parts_detachment_and_missing_anchor(tmp_path):
    payload = case()
    payload["contexts"][0]["metadata"] = build_evidence_lineage(
        source_unit_id="returns",
        source_text=SOURCE + " Other content.",
        linked_parts=[
            {"id": "a", "role": "policy", "text": ANSWER},
            {"id": "b", "role": "condition", "text": CONDITION},
        ],
    )
    base = save(tmp_path, payload, "base")
    payload["contexts"][0]["text"] = ANSWER
    broken = save(tmp_path, payload, "broken")
    assert compare_trace_files(base, broken)["summary"]["new_root_causes"] == [
        "linked_part_dropped"
    ]
    payload["contexts"][0]["text"] = "Other content."
    unanchored = compare_trace_files(broken, save(tmp_path, payload))
    assert unanchored["evidence_integrity"]["unknown"]
    assert unanchored["summary"]["resolved_failures"] == 0
    payload["contexts"][0]["text"] = "Not from the captured source"
    detached = compare_trace_files(broken, save(tmp_path, payload))
    assert "selected_text_not_in_source" in detached["summary"]["new_root_causes"]
    assert detached["summary"]["claim_regression"]
    assert detached["evidence_integrity"]["resolved_issues"] == []


def test_optional_declarations_and_legacy_snapshot_replay(tmp_path):
    payload = case()
    lineage(payload)["material_spans"][0]["required"] = False
    del lineage(payload)["schema_version"]
    suite = create_suite_from_trace_files([save(tmp_path, payload)])
    # A pre-1.3.1 cached QA record lacks the new integrity fields.
    del suite["cases"][0]["baseline_qa"]["inspection"]["evidence_integrity"]
    payload["contexts"][0]["text"] = ANSWER
    assert replay(suite, payload)["summary"]["status"] == "passed"
    payload["contexts"][0]["metadata"].clear()
    assert replay(suite, payload)["summary"]["failed"] == 1


def test_report_escapes_source_and_does_not_copy_missing_text(tmp_path):
    payload = case()
    lineage(payload)["source_unit_id"] = "<script>demo</script>"
    base = save(tmp_path, payload, "base")
    payload["contexts"][0]["text"] = ANSWER
    result = compare_trace_files(base, save(tmp_path, payload))
    html = CompareReportGenerator().render(result)
    assert "&lt;script&gt;demo&lt;/script&gt;" in html
    assert "<script>demo</script>" not in html
    assert CONDITION not in html


@pytest.mark.parametrize(
    "kind", ["unsupported_version", "numeric_id", "duplicate", "duplicate_part"]
)
def test_malformed_lineage_cannot_assert_a_loss(kind):
    payload = case(ANSWER)
    if kind == "unsupported_version":
        lineage(payload)["schema_version"] = "99.0"
    elif kind == "numeric_id":
        lineage(payload)["source_unit_id"] = 123
    elif kind == "duplicate":
        payload["contexts"] *= 2
    else:
        lineage(payload)["material_spans"] *= 2
    audit = audit_evidence_integrity(load_trace(payload))
    assert audit["status"] == "not_captured"
    assert audit["issues"] == []
    assert audit["summary"]["unknown_contexts"] == len(payload["contexts"])
