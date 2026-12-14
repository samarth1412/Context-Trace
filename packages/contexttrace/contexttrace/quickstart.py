"""Run a small FAQ regression and repair with the base SDK."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from contexttrace.dashboard import comparison, render_dashboard
from contexttrace.integrations.langchain_stages import (
    LangChainEvidence,
    bind_langchain_qa,
)
from contexttrace.verify.schema import RAGTrace


def _pipeline(change: str) -> RAGTrace:
    question = "What is the Atlas return window?"
    answer = "Atlas accepts returns within 30 days."
    documents = []
    for unit, q, a in (
        ("eligibility", "Which items qualify?", "The item must be unused."),
        ("window", question, answer),
    ):
        doc = {"id": unit, "page_content": f"{q}\n{a}", "metadata": {"chunk_id": unit}}
        documents.append(bind_langchain_qa(doc, question=q, answer=a))

    def compress(docs: list[dict]) -> list[dict]:
        for doc in docs:
            if change == "candidate" and doc["id"] == "eligibility":
                doc["page_content"] = doc["page_content"].splitlines()[0]
        return docs

    recorder = LangChainEvidence(documents)
    recorder.select("rerank", lambda docs: list(reversed(docs)))
    selected = recorder.select("compression", compress)
    return recorder.trace(
        query=question,
        answer=selected[0]["page_content"].splitlines()[1],
        metadata={"case_id": "returns_faq", "revision": change},
    )


def run_example(folder: Path) -> str:
    traces = {name: _pipeline(name) for name in ("baseline", "candidate", "fixed")}
    runs = [
        comparison(traces["baseline"], traces[key], title=title)
        for key, title in (
            ("candidate", "Truncated answer"),
            ("fixed", "Restored answer"),
        )
    ]
    outputs = {
        f"{name}.json": json.dumps(trace.to_dict(), indent=2) + "\n"
        for name, trace in traces.items()
    }
    outputs["review.html"] = render_dashboard(runs, demo=True)
    folder.mkdir(parents=True, exist_ok=True)
    pending = []
    for name, content in outputs.items():
        path = folder / name
        if path.is_symlink() or (
            path.exists()
            and (not path.is_file() or path.read_bytes() != content.encode("utf-8"))
        ):
            raise ValueError(
                f"Keeping existing {path}. Choose a fresh directory with --out."
            )
        if not path.exists():
            pending.append((path, content))
    for path, content in pending:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)

    lines = ["Atlas FAQ · synthetic data", ""]
    for run in runs:
        report = run["report"]
        req = report["requirements"]
        lines.append(
            f"{report['status'].upper():5}  {run['title']}  ·  "
            f"{report['answer_support']['after']:.0%} answer support  ·  "
            f"{req['retained']}/{req['expected']} required items kept"
        )
    lines.extend(
        [
            "",
            "Compression removed “The item must be unused.” The repair keeps both FAQ fields.",
            f"Open {(folder / 'review.html').resolve().as_uri()}",
            "",
            "Replay the checks in order. The first exits 1 and the second exits 0.",
            f"  cd {shlex.quote(str(folder))}",
            "  contexttrace compare baseline.json candidate.json --ci --show-ids",
            "  contexttrace compare baseline.json fixed.json --ci --show-ids",
        ]
    )
    return "\n".join(lines)
