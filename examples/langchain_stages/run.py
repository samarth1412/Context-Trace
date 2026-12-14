"""An offline two-stage FAQ pipeline with real LangChain documents and runnables."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from contexttrace import LangChainEvidence, bind_langchain_qa, write_rag_trace
from contexttrace.verify.ci import compare_for_ci, render_ci_summary

FAQ = [
    ("eligibility", "Which items qualify?", "The item must be unused.", 0.8),
    ("window", "What is the Atlas return window?", "Atlas accepts returns within 30 days.", 0.9),
]
SCENARIOS = ("fixed", "truncate", "drop", "gap", "split", "paraphrase", "reversal")


def rank(documents, limit):
    return sorted(documents, key=lambda doc: doc.metadata["score"], reverse=True)[:limit]


def compress(documents, scenario):
    for doc in documents:
        if doc.id == "eligibility" and scenario in ("truncate", "gap"):
            yield doc.model_copy(update={"page_content": doc.page_content.splitlines()[0]})
        elif doc.id == "eligibility" and scenario in ("paraphrase", "reversal"):
            answer = "Only unused items qualify." if scenario == "paraphrase" else "The item must be used."
            yield doc.model_copy(update={"page_content": doc.page_content.splitlines()[0] + "\n" + answer})
        elif scenario == "split":
            for index, line in enumerate(doc.page_content.splitlines()):
                yield doc.model_copy(update={"id": f"{doc.id}_{index}", "page_content": line})
        else:
            yield doc


def pipeline(scenario="fixed"):
    docs = []
    for unit, question, answer, score in FAQ:
        doc = Document(id=unit, page_content=f"{question}\n{answer}", metadata={"score": score})
        docs.append(bind_langchain_qa(doc, question=question, answer=answer))
    ranker = RunnableLambda(lambda ds: rank(ds, 1 if scenario == "drop" else 2))
    compressor = RunnableLambda(lambda ds: list(compress(ds, scenario)))
    recorder = LangChainEvidence(docs, scope="unit")
    recorder.select("rerank", ranker, capture=scenario != "gap")
    selected = recorder.select("compression", compressor)
    answer = "\n".join(doc.page_content for doc in selected).splitlines()[1]
    return recorder.trace(query=FAQ[1][1], answer=answer, metadata={"case_id": "returns_faq"})


def demo():
    with TemporaryDirectory() as folder:
        base = write_rag_trace(pipeline(), Path(folder) / "base.json")
        for scenario in ("truncate", "drop", "gap", "split", "fixed"):
            path = write_rag_trace(pipeline(scenario), Path(folder) / "candidate.json")
            result = compare_for_ci(base, path, show_ids=True)
            print(f"### {scenario}\n\n{render_ci_summary(result)}")
            expected = "pass" if scenario in ("split", "fixed") else "block"
            if result["status"] != expected:
                raise SystemExit(f"Expected {expected} for {scenario}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS, help="Print a single portable trace as JSON.")
    args = parser.parse_args()
    if args.scenario:
        print(json.dumps(pipeline(args.scenario).to_dict(), indent=2))
    else:
        demo()
