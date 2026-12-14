"""Public exports and optional model review must respect the reviewed trace boundaries."""

import json
import re
from pathlib import Path

import pytest

from contexttrace import LangChainEvidence, bind_langchain_qa, write_rag_trace
from contexttrace.cli import main
from contexttrace.dashboard import comparison, generate_dashboard
from contexttrace.verify.ci import compare_for_ci, render_ci_summary
from contexttrace.verify.local_nli import NLIResult
from contexttrace.verify.schema import load_trace

ROOT = Path(__file__).resolve().parents[3]
QUESTION = "Who qualifies?"
ANSWER = "The item must be unused."
REWRITE = "Only unused items qualify."


def capture(text=ANSWER, *, hide=False, title="Returns", changed_claim=False, drop=False):
    doc = {"page_content": QUESTION + "\n" + ANSWER, "metadata": {"chunk_id": "policy"}}
    run = LangChainEvidence([bind_langchain_qa(doc, question=QUESTION, answer=ANSWER)])
    run.select("rank", lambda docs: docs, capture=not hide)

    def compress(docs):
        docs[0]["page_content"] = QUESTION + ("\n" + text if text else "")
        return [] if drop else docs

    run.select("compress", compress)
    return run.trace(
        query=title,
        answer="It must be broken." if changed_claim else QUESTION,
        metadata={"private": "PRIVATE_MARKER"},
    )


def yes(*args):
    return NLIResult("entailment", 0.98)


def payload(page):
    return json.loads(
        re.search(r'<script type="application/json" id="payload">(.*?)</script>', page).group(1)
    )


def test_demo_matches_packaged_renderer(tmp_path):
    path = tmp_path / "index.html"
    assert main(["dashboard", "--demo", "--out", str(path)]) == 0
    page = path.read_text(encoding="utf-8")
    assert page == (ROOT / "docs/demo/index.html").read_text(encoding="utf-8")
    result = payload(page)
    assert result["demo"]
    assert [r["report"]["status"] for r in result["runs"]] == [
        "block",
        "block",
        "block",
        "warn",
        "block",
        "pass",
        "pass",
    ]
    assert result["runs"][0]["candidate"]["columns"][-1]["states"].count("missing") == 1
    assert result["runs"][2]["candidate"]["columns"][1]["states"] == ["unknown"] * 4
    assert result["runs"][3]["report"]["semantic_review"]["advisory"]


def test_private_projection_escapes_embedded_html_and_redacts_exports(tmp_path):
    bad = "</script><img src=x onerror=alert(1)>&\u2028end"
    paths = [
        write_rag_trace(capture(t, title=bad), tmp_path / f"{i}.json")
        for i, t in enumerate([ANSWER, "", ANSWER])
    ]
    output = tmp_path / "review.html"
    generate_dashboard(output, tuple(paths))
    page = output.read_text(encoding="utf-8")
    assert bad not in page and "PRIVATE_MARKER" not in page and str(tmp_path) not in page
    assert "default-src 'none'" in page and "<script src=" not in page
    data = payload(page)
    assert not data["demo"] and len(data["runs"]) == 2
    run = data["runs"][0]
    assert run["query"] == bad
    assert run["report"] == compare_for_ci(paths[0], paths[1])
    assert "policy" not in json.dumps(run["report"])
    assert run["candidate"]["columns"][-1]["states"] == ["present", "missing"]


def test_single_selection_and_missing_lineage(tmp_path):
    baseline = load_trace(json.loads((ROOT / "examples/evidence_ci/baseline.json").read_text()))
    raw = baseline.to_dict()
    raw["contexts"][0]["text"] = baseline.answer
    r = comparison(baseline, load_trace(raw), title="candidate")
    assert r["candidate"]["columns"][-1]["states"] == ["present", "present", "missing"]
    raw["contexts"][0]["metadata"] = {}
    r = comparison(baseline, load_trace(raw), title="unknown")
    assert r["report"]["unknown"] and not r["candidate"]["columns"]


def test_cli_rejects_unsafe_combinations(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    base = write_rag_trace(capture(), tmp_path / "base.json")
    path = write_rag_trace(capture(REWRITE), tmp_path / "test.json")
    original = Path(base).read_bytes()
    for args in (
        [],
        [base],
        [base, path, "--demo"],
        [base, path, "--out", base],
        [base, path, "--allow-paraphrases"],
    ):
        assert main(["dashboard", *args]) == 2
    assert Path(base).read_bytes() == original
    assert main(["compare", base, path, "--allow-paraphrases"]) == 2
    capsys.readouterr()
    assert main(["compare", base, path, "--ci", "--semantic-model", str(tmp_path), "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "error"


def test_model_is_advisory_unless_opted_in(tmp_path):
    base = write_rag_trace(capture(), tmp_path / "base.json")
    path = write_rag_trace(capture(REWRITE), tmp_path / "candidate.json")
    calls = []

    def probe(x, y):
        calls.append((x, y))
        return yes()

    strict = compare_for_ci(base, path)
    assert strict["status"] == "block" and "semantic_review" not in strict
    assert compare_for_ci(base, path, classifier=probe)["status"] == "block"
    assert calls == [(ANSWER, REWRITE), (REWRITE, ANSWER)]
    report = compare_for_ci(base, path, classifier=yes, allow_paraphrases=True)
    assert report["status"] == "warn" and report["unknown"]
    assert report["requirements"] == strict["requirements"]
    assert report["semantic_review"]["decision"] == "likely_equivalent"
    assert "Paraphrase allowance" in render_ci_summary(report)
    assert REWRITE not in json.dumps(report) and ANSWER not in json.dumps(report)
    with pytest.raises(ValueError):
        compare_for_ci(
            base, path, classifier=yes, allow_paraphrases=True, fail_on=("unknown_integrity",)
        )


@pytest.mark.parametrize(
    "options",
    [
        {"text": ""},
        {"text": REWRITE, "drop": True},
        {"text": REWRITE, "hide": True},
        {"text": REWRITE, "changed_claim": True},
        {"text": "It must not be unused."},
        {"text": "The item may be unused."},
        {"text": "Only 2 unused items qualify."},
        {"text": "x" * 410},
    ],
)
def test_never_waive_losses_or_other_regressions(options):
    def no_call(*args):
        pytest.fail("Ineligible input reached the classifier")

    report = comparison(
        capture(), capture(**options), title="test", classifier=no_call, allow_paraphrases=True
    )["report"]
    assert report["status"] == "block" and report["semantic_review"]["decision"] in {
        "ineligible",
        "protected_terms_changed",
    }


@pytest.mark.parametrize(
    "label,confidence,expected",
    [
        ("neutral", 0.999, "uncertain"),
        ("entailment", 0.949, "uncertain"),
        ("contradiction", 0.995, "contradiction"),
    ],
)
def test_requires_both_directions(label, confidence, expected):
    answers = iter([yes(), NLIResult(label, confidence)])
    report = comparison(
        capture(),
        capture(REWRITE),
        title="test",
        classifier=lambda *_: next(answers),
        allow_paraphrases=True,
    )["report"]
    assert report["status"] == "block" and report["semantic_review"]["decision"] == expected


def test_reject_invalid_scores():
    with pytest.raises(ValueError):
        comparison(
            capture(),
            capture(REWRITE),
            title="test",
            classifier=lambda *_: NLIResult("entailment", float("nan")),
        )
