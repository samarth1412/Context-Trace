"""Reproduce the authored pilot with a separately checked out 1.3.0 reader."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from contexttrace import (
    LangChainEvidence,
    bind_langchain_evidence_lineage,
    bind_langchain_qa,
    build_evidence_lineage,
)
from contexttrace.verify.ci import compare_for_ci

HERE = Path(__file__).resolve().parent
MANIFEST = "108d6dccf7b1f4704a43cf75f663f6a2e50c7c881ea8d0534eb76d6818d9531c"
KEY = "contexttrace_evidence"
PREFIX = "Eligibility rules."
CONDITION = "Membership is required."


def langchain(case, variant):
    name, answer, question, detail, paraphrase = case
    faq = Document(id="faq", page_content=f"{question}\n{detail}")
    terms = Document(id="terms", page_content=PREFIX + " " + CONDITION)
    rule = Document(id="rule", page_content=answer)
    capture = LangChainEvidence(
        [
            bind_langchain_qa(faq, question=question, answer=detail),
            bind_langchain_evidence_lineage(
                terms,
                source_document=terms,
                material_spans=[{"id": "condition", "role": "condition", "text": CONDITION}],
            ),
            bind_langchain_evidence_lineage(
                rule,
                source_document=rule,
                material_spans=[{"id": "rule", "role": "rule", "text": answer}],
            ),
        ]
    )

    def rank(docs):
        if variant == "remove":
            return docs[1:]
        if variant in ("cut_early", "gap"):
            docs[0].page_content = question
        return docs[::-1] if variant == "reorder" else docs

    def assemble(docs):
        result = []
        for doc in docs:
            if doc.id == "faq":
                if variant == "split":
                    result.extend(
                        doc.model_copy(update={"id": f"part{i}", "page_content": line})
                        for i, line in enumerate(doc.page_content.splitlines())
                    )
                    continue
                if variant == "cut_late":
                    doc.page_content = question
                if variant == "paraphrase":
                    doc.page_content = question + "\n" + paraphrase
                if variant == "whitespace":
                    doc.page_content = doc.page_content.replace("\n", "    ")
            if doc.id == "terms" and variant == "qualifier":
                doc.page_content = PREFIX
            result.append(doc)
        return result

    capture.select("rank", RunnableLambda(rank), capture=variant != "gap")
    capture.select("assemble", RunnableLambda(assemble))
    return capture.trace(query=f"What is the {name} rule?", answer=answer).to_dict()


def plain(case, variant):
    """A dict-based pipeline emits the portable contract without the wrapper."""
    name, answer, question, detail, paraphrase = case
    records = {"rule": answer, "terms": PREFIX + " " + CONDITION, "faq": question + " " + detail}
    sources = []
    for unit, text in records.items():
        fields = {
            "faq": [("question", question), ("answer", detail)],
            "rule": [("rule", answer)],
            "terms": [("condition", CONDITION)],
        }[unit]
        parts = [{"id": k, "role": k, "text": v} for k, v in fields]
        kind = "linked_parts" if unit == "faq" else "material_spans"
        sources.append(
            build_evidence_lineage(source_unit_id=unit, source_text=text, **{kind: parts})[KEY]
        )
    if variant == "remove":
        records.pop("faq")
    if variant in ("gap", "cut_early"):
        records["faq"] = question
    ranked = list(records.items())
    if variant == "reorder":
        ranked.reverse()
    selected = []
    for unit, text in ranked:
        parts = [text]
        if unit == "faq":
            parts = {
                "split": [question, detail],
                "whitespace": [question + "\t" + detail],
                "paraphrase": [question + " " + paraphrase],
                "cut_late": [question],
            }.get(variant, parts)
        if unit == "terms" and variant == "qualifier":
            parts = [PREFIX]
        selected.extend((unit, part) for part in parts)

    def snapshot(stage, rows):
        return {
            "name": stage,
            "complete": True,
            "outputs": [
                {"context_id": str(i), "source_unit_id": unit, "text": text}
                for i, (unit, text) in enumerate(rows)
            ],
        }

    stages = [snapshot("rank", ranked), snapshot("assemble", selected)]
    if variant == "gap":
        stages[0] = {"name": "rank", "complete": False, "outputs": None}
    return {
        "query": f"What is the {name} rule?",
        "answer": answer,
        "contexts": [{"id": str(i), "text": text} for i, (_, text) in enumerate(selected)],
        "metadata": {
            KEY: {"schema_version": "stages/1.0", "scope": "unit", "sources": sources, "stages": stages}
        },
    }


def assertion(base, candidate):
    def normalize(text):
        return " ".join(text.casefold().split())

    losses = {}
    gap = False
    for stage in candidate["metadata"][KEY]["stages"]:
        if not stage["complete"]:
            gap = True
            continue
        for source in base["metadata"][KEY]["sources"]:
            texts = [
                normalize(f["text"])
                for f in stage["outputs"]
                if f["source_unit_id"] == source["source_unit_id"]
            ]
            for item in source.get("material_spans", []) + source.get("linked_parts", []):
                if any(normalize(item["text"]) in text for text in texts):
                    losses.pop(item["id"], None)
                else:
                    losses.setdefault(item["id"], None if gap else stage["name"])
        gap = False
    return losses


def legacy(trace):
    # 1.3 can only inspect surviving contexts. Supply the same source and
    # requirements on every surviving fragment, including split siblings.
    record = trace["metadata"][KEY]
    sources = {s["source_unit_id"]: s for s in record["sources"]}
    contexts = [
        {"id": f["context_id"], "text": f["text"], "metadata": {KEY: sources[f["source_unit_id"]]}}
        for f in record["stages"][-1]["outputs"]
    ]
    return {**trace, "contexts": contexts, "metadata": {}}


def run(reference):
    data = (HERE / "manifest.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != MANIFEST:
        raise ValueError("The frozen study manifest changed.")
    manifest = json.loads(data)
    rows = []
    old_inputs = []
    with TemporaryDirectory() as directory:
        a, b = (Path(directory) / f"{k}.json" for k in ("base", "candidate"))
        for pipeline in manifest["pipelines"]:
            build = {"langchain": langchain, "plain": plain}[pipeline]
            for case in manifest["sources"]:
                base = build(case, "keep")
                a.write_text(json.dumps(base))
                for variant, expected in manifest["variants"].items():
                    candidate = build(case, variant)
                    b.write_text(json.dumps(candidate))
                    result = compare_for_ci(a, b, show_ids=True)
                    old_inputs.append([legacy(base), legacy(candidate)])
                    found = {
                        f["item"]: f["stage"]
                        for f in result["findings"]
                        if f["change"] == "new" and f["item"] != "—"
                    }
                    direct = assertion(base, candidate)
                    target = {item: expected[0] for item in expected[1]} if expected else {}
                    rows.append(
                        {
                            "pipeline": pipeline,
                            "source": case[0],
                            "change": variant,
                            "loss": bool(expected),
                            "expected": target,
                            "located": found,
                            "direct": direct,
                            "blocks": {"substring": bool(direct), "stages": result["status"] == "block"},
                            "unknown": result["unknown"],
                        }
                    )
    old = subprocess.run(
        [sys.executable, "-I", str(HERE / "legacy.py"), str(reference.resolve())],
        input=json.dumps(old_inputs),
        capture_output=True,
        text=True,
    )
    if old.returncode:
        raise RuntimeError(old.stderr)
    outcomes = json.loads(old.stdout)
    if len(outcomes) != len(rows):
        raise ValueError("Incomplete legacy run.")
    for row, outcome in zip(rows, outcomes):
        row["blocks"].update(outcome)
    summary = {}
    for key in rows[0]["blocks"]:
        summary[key] = {
            "blocked_losses": sum(row["loss"] and row["blocks"][key] for row in rows),
            "blocked_clean": sum(not row["loss"] and row["blocks"][key] for row in rows),
            "exact_stage_and_items": sum(
                row["loss"] and row["expected"] == row["direct" if key == "substring" else "located"]
                for row in rows
            )
            if key in ("substring", "stages")
            else None,
        }
    summary["stages"]["unknown_pairs"] = sum(row["unknown"] for row in rows)
    summary["stages"]["confirmed_losses"] = sum(
        row["loss"] and not row["unknown"] and bool(row["located"]) for row in rows
    )
    return {"manifest_sha256": MANIFEST, "pairs": len(rows), "summary": summary, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reference", type=Path, required=True, help="Path to the 1.3.0 packages/contexttrace directory"
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = run(args.reference)
    args.out.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results["summary"], indent=2))
