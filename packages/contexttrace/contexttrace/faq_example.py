"""Editable Atlas example. Use sanitized fixtures in CI and keep private traces local."""

from __future__ import annotations

import argparse
from pathlib import Path

from contexttrace import LangChainEvidence, bind_langchain_qa, write_rag_trace

# Set this to True on a test branch to drop the unused-item condition.
TRUNCATE = False


def capture_faq(rows, query, ranker, compressor, generate, *, case_id, revision):
    """Connect your app's selectors here. Each row is (full document, question, answer)."""
    sources = [bind_langchain_qa(doc, question=q, answer=a) for doc, q, a in rows]
    run = LangChainEvidence(sources)
    run.select("rerank", ranker)
    selected = run.select("compression", compressor)
    return run.trace(
        query=query,
        answer=generate(selected),
        metadata={"case_id": case_id, "revision": revision},
    )


def pipeline(revision: str):
    question = "What is the Atlas return window?"
    rows = []
    for unit, q, a in (
        ("eligibility", "Which items qualify?", "The item must be unused."),
        ("window", question, "Atlas accepts returns within 30 days."),
    ):
        doc = {"id": unit, "page_content": f"{q}\n{a}", "metadata": {"chunk_id": unit}}
        rows.append((doc, q, a))

    def compress(docs):
        for doc in docs:
            if revision == "candidate" and doc["id"] == "eligibility":
                doc["page_content"] = doc["page_content"].splitlines()[0]
        return docs

    return capture_faq(
        rows,
        question,
        ranker=lambda docs: list(reversed(docs)),
        compressor=compress,
        generate=lambda docs: docs[0]["page_content"].splitlines()[1],
        case_id="returns_faq",
        revision=revision,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--truncate", action="store_true", help="Simulate a broken change."
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="Candidate trace JSON file."
    )
    args = parser.parse_args()
    if args.out.resolve() == Path(__file__).with_name("baseline.json").resolve():
        parser.error("Keep the reviewed baseline separate from candidate output.")
    write_rag_trace(
        pipeline("candidate" if TRUNCATE or args.truncate else "fixed"), args.out
    )
