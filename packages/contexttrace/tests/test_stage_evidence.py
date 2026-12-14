"""Stage capture invariants, including the path with no optional dependencies."""

import asyncio
import json
from copy import deepcopy

import jsonschema
import pytest

from contexttrace import (
    LangChainEvidence,
    PrivacyPolicy,
    audit_evidence_integrity,
    bind_langchain_evidence_lineage,
    bind_langchain_qa,
    diagnose_payload,
    load_json_schema,
    write_rag_trace,
)
from contexttrace.cli import main
from contexttrace.repair import build_repair_plan, render_repair_plan
from contexttrace.verify.ci import compare_for_ci, render_ci_summary
from contexttrace.verify.schema import load_trace
from contexttrace.verify.suite import create_suite_from_trace_files, run_suite

QUESTION = "When can I exchange this?"
ANSWER = "Only before the event."
TEXT = f"{QUESTION} {ANSWER}"
KEY = "contexttrace_evidence"


def source():
    doc = {"page_content": TEXT, "metadata": {"chunk_id": "ticket", "score": 0.5}}
    return bind_langchain_qa(doc, question=QUESTION, answer=ANSWER)


def test_cancel_and_retry_async_stage():
    async def exercise():
        run = LangChainEvidence([source()])
        run.select("rank", lambda docs: docs)
        entered = asyncio.Event()

        async def slow(docs):
            docs[0]["page_content"] = "Uncommitted"
            entered.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(run.aselect("compress", slow))
        await entered.wait()
        with pytest.raises(RuntimeError, match="active selection"):
            run.select("overlap", lambda docs: docs)
        with pytest.raises(RuntimeError, match="active selection"):
            run.trace(query=QUESTION, answer=ANSWER)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        async def retry(docs):
            assert docs[0]["page_content"] == TEXT
            return docs

        returned = await run.aselect("compress", retry)
        returned[0]["page_content"] = "Later mutation"
        assert run.trace(query=QUESTION, answer=ANSWER).contexts[0].text == TEXT

    asyncio.run(exercise())


def test_async_langchain_runnable_matches_sync_and_preserves_gap():
    runnable = pytest.importorskip("langchain_core.runnables").RunnableLambda

    async def exercise():
        run = LangChainEvidence([source()])
        calls = []

        async def rank(docs):
            calls.append("rank")
            docs[0]["page_content"] = QUESTION
            return docs

        await run.aselect("rank", runnable(rank), capture=False)
        await run.aselect("assemble", runnable(lambda docs: docs))
        assert calls == ["rank"]
        assert run.trace(query=QUESTION, answer=QUESTION).to_dict() == capture("gap").to_dict()

    asyncio.run(exercise())


def capture(mode="good", scope="unit"):
    run = LangChainEvidence([source()], scope=scope)

    def rank(docs):
        if mode in ("early", "gap", "restored"):
            docs[0]["page_content"] = QUESTION
        return [] if mode == "drop" else docs

    def assemble(docs):
        if mode == "split":
            return [
                dict(docs[0], id=str(i), page_content=part) for i, part in enumerate((QUESTION, ANSWER))
            ]
        if mode == "restored":
            docs[0]["page_content"] = TEXT
        if mode == "late":
            docs[0]["page_content"] = QUESTION
        if mode == "paraphrase":
            docs[0]["page_content"] = "Exchanges must precede the event."
        return docs

    run.select("rank", rank, capture=mode != "gap")
    run.select("assemble", assemble)
    return run.trace(query=QUESTION, answer=QUESTION)


@pytest.fixture(autouse=True)
def isolate_outputs(monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)


@pytest.mark.parametrize(
    "mode,stage,count", [("early", "rank", 1), ("late", "assemble", 1), ("drop", "rank", 2)]
)
def test_location_and_coverage_across_consumers(tmp_path, mode, stage, count):
    base = write_rag_trace(capture(), tmp_path / "before.json")
    trace = capture(mode)
    path = write_rag_trace(trace, tmp_path / "after.json")
    diff = compare_for_ci(base, path, show_ids=True)
    assert diff["status"] == "block" and not diff["unknown"]
    assert diff["new_losses"] == count
    assert diff["requirements"]["assessed"] == 2
    assert diff["requirements"]["retained"] == 2 - count
    assert {finding["stage"] for finding in diff["findings"]} == {stage}
    assert diff["findings"][0]["code"] == (
        "source_unit_dropped" if mode == "drop" else "linked_part_dropped"
    )
    assert main(["compare", base, path, "--ci"]) == 1
    assert main(["inspect", path, "--fail-on", "evidence_integrity"]) == 1
    assert diagnose_payload(trace.to_dict())["findings"][0]["transformation"] == stage
    assert stage in render_repair_plan(build_repair_plan(path))
    assert compare_for_ci(path, base)["resolved_losses"] == count
    suite = create_suite_from_trace_files([base], require_integrity=True)
    jsonschema.validate(suite, load_json_schema("IntegritySuiteV03"))
    result = run_suite(suite, endpoint="https://example.invalid", caller=lambda *_: trace.to_dict())
    assert result["summary"]["failed"] == 1
    assert result["summary"]["new_evidence_losses"] == count


def test_omission_is_an_interval_and_existing_losses_do_not_resolve(tmp_path):
    def save(mode):
        return write_rag_trace(capture(mode), tmp_path / (mode + ".json"))

    gap = compare_for_ci(save("good"), save("gap"), show_ids=True)
    assert gap["status"] == "block" and gap["unknown"]
    finding = gap["findings"][0]
    assert finding["stage"] == "—" and finding["after_stage"] == "source"
    assert finding["through_stage"] == "assemble"
    assert "source → assemble (interval)" in render_ci_summary(gap)
    assert compare_for_ci(save("early"), save("drop"))["resolved_losses"] == 0
    assert compare_for_ci(save("drop"), save("early"))["resolved_losses"] == 1
    assert compare_for_ci(save("good"), save("restored"))["status"] == "pass"
    detached = compare_for_ci(save("early"), save("paraphrase"))
    assert detached["unknown"] and detached["resolved_losses"] == 0
    assert detached["findings"][0]["code"] == "selected_text_not_in_source"
    assert "semantic impact unknown" in render_ci_summary(detached)


def test_join_scope_is_reviewed_and_never_crosses_sources(tmp_path):
    base = write_rag_trace(capture(), tmp_path / "before.json")
    path = write_rag_trace(capture("split"), tmp_path / "split.json")
    assert compare_for_ci(base, path)["status"] == "pass"
    fragment = write_rag_trace(capture("split", "fragment"), tmp_path / "fragment.json")
    assert compare_for_ci(base, fragment)["unknown"]
    strict = write_rag_trace(capture(scope="fragment"), tmp_path / "strict.json")
    assert compare_for_ci(strict, fragment)["new_losses"] == 2
    other = source()
    other["metadata"][KEY]["source_unit_id"] = "other"
    other["metadata"]["chunk_id"] = "other"
    run = LangChainEvidence([source(), other])
    run.select("filter", lambda docs: docs[:1])
    issues = audit_evidence_integrity(run.trace(query=QUESTION, answer=ANSWER))["issues"]
    assert [issue["source_unit_id"] for issue in issues] == ["other", "other"]


@pytest.mark.parametrize(
    "change",
    [
        "version",
        "empty",
        "incomplete",
        "missing",
        "unknown_parent",
        "wrong_text",
        "duplicate",
        "invalid_offset",
        "scope",
        "different_name",
        "reorder",
        "revised",
        "removed",
        "wrong_parent",
    ],
)
def test_bad_or_changed_capture_is_not_a_confirmed_loss(tmp_path, change):
    base = write_rag_trace(capture(), tmp_path / "before.json")
    raw = capture("late").to_dict()
    record = raw["metadata"][KEY]
    stages = record["stages"]
    source = record["sources"][0]
    if change == "version":
        record["schema_version"] = "stages/9"
    elif change == "empty":
        record["sources"] = []
    elif change == "incomplete":
        stages[0].pop("complete")
    elif change == "missing":
        stages.pop(0)
    elif change == "unknown_parent":
        stages[0]["outputs"][0]["source_unit_id"] = "made_up"
    elif change == "wrong_text":
        raw["contexts"][0]["text"] = TEXT
    elif change == "duplicate":
        record["sources"].append(source)
    elif change == "invalid_offset":
        stages[0]["outputs"][0]["start"] = False
    elif change == "scope":
        record["scope"] = "bad"
    elif change == "different_name":
        stages[0]["name"] = "CANDIDATE_PRIVATE"
    elif change == "reorder":
        stages.reverse()
    elif change == "revised":
        source["source_text"] += " New revision."
    elif change == "removed":
        source["linked_parts"].pop()
    else:
        raw["contexts"][0]["metadata"]["contexttrace_parent"] = "other"
    candidate = write_rag_trace(load_trace(raw), tmp_path / "after.json")
    report = compare_for_ci(base, candidate, show_ids=True)
    assert report["unknown"] and report["status"] == "block"
    assert report["new_losses"] == 0 and report["requirements"]["assessed"] == 0
    assert "CANDIDATE_PRIVATE" not in str(report)


def test_exact_offsets_for_repeated_text_and_optional_spans():
    doc = {"page_content": "yes no yes", "metadata": {"chunk_id": "votes"}}
    doc = bind_langchain_evidence_lineage(
        doc,
        source_document=doc,
        material_spans=[
            {"id": "second", "role": "vote", "text": "yes", "start": 7},
            {"id": "optional", "role": "note", "text": "no", "required": False},
        ],
    )
    for offset in (0, 7, None):
        run = LangChainEvidence([doc])

        def select(ds):
            ds[0]["page_content"] = "yes"
            if offset is not None:
                ds[0]["metadata"]["contexttrace_start"] = offset
            return ds

        run.select("vote", select)
        if offset is None:
            with pytest.raises(ValueError, match="exact selection offset"):
                run.trace(query="Vote?", answer="yes")
        else:
            audit = audit_evidence_integrity(run.trace(query="Vote?", answer="yes"))
            assert len(audit["issues"]) == int(offset == 0)
            assert audit["contexts"][0]["required_items"] == 1


def test_capture_keeps_sensitive_history_out_of_public_outputs(tmp_path):
    trace = capture("early")
    base = write_rag_trace(capture(), tmp_path / "before.json")
    path = write_rag_trace(trace, tmp_path / "after.json")
    public = compare_for_ci(base, path)
    protected = PrivacyPolicy(log_chunk_text=False).sanitize(
        "/v1/traces/start", {"metadata": trace.metadata}
    )
    assert KEY not in protected["metadata"]
    for value in (ANSWER, QUESTION, "ticket"):
        assert value not in json.dumps(public) + render_ci_summary(public) + json.dumps(protected)
    assert ANSWER not in json.dumps(trace.contexts[0].to_dict())


def test_capture_is_request_local_and_rejects_detached_outputs():
    doc = source()
    original = deepcopy(doc)
    recorder = LangChainEvidence([doc])
    with pytest.raises(ValueError, match="parent"):
        recorder.select("lossy", lambda _: [{"page_content": "oops"}])
    returned = recorder.select("rank", lambda ds: ds)
    returned[0]["page_content"] = "changed later"
    assert doc == original
    assert recorder.trace(query=QUESTION, answer=ANSWER).contexts[0].text == TEXT
    with pytest.raises(ValueError, match="unique"):
        recorder.select("rank", lambda ds: ds)
    recorder.select("uncaptured", lambda ds: ds, capture=False)
    with pytest.raises(ValueError, match="final"):
        recorder.trace(query=QUESTION, answer=ANSWER)


def test_real_langchain_document_and_runnable():
    Document = pytest.importorskip("langchain_core.documents").Document
    RunnableLambda = pytest.importorskip("langchain_core.runnables").RunnableLambda
    doc = Document(id="ticket", page_content=TEXT, metadata={"score": 0.8})
    run = LangChainEvidence([bind_langchain_qa(doc, question=QUESTION, answer=ANSWER)])
    run.select("rank", RunnableLambda(lambda docs: docs))
    run.select(
        "compress", RunnableLambda(lambda docs: [docs[0].model_copy(update={"page_content": QUESTION})])
    )
    trace = run.trace(query=QUESTION, answer=QUESTION)
    assert trace.contexts[0].metadata["score"] == 0.8
    assert doc.metadata == {"score": 0.8}
    assert audit_evidence_integrity(trace)["issues"][0]["transformation"] == "compress"
