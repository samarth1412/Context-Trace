"""Local repeatability check for the in-memory integrity path, excluding answer verification."""

import json
import platform
import statistics
import subprocess
import sys
import time
import tracemalloc

from contexttrace import LangChainEvidence, audit_evidence_integrity, bind_langchain_evidence_lineage
from contexttrace.evidence_integrity import compare_integrity


def capture(shortened):
    documents = []
    for i in range(10):
        condition = "Membership is required."
        text = (f"Policy {i}. " + "word " * 420)[: 2047 - len(condition)] + " " + condition
        doc = {"page_content": text, "metadata": {"chunk_id": str(i)}}
        documents.append(
            bind_langchain_evidence_lineage(
                doc,
                source_document=doc,
                material_spans=[{"id": "membership", "role": "condition", "text": condition}],
            )
        )

    def compress(docs):
        if shortened:
            docs[0]["page_content"] = docs[0]["page_content"][:1024].rstrip()
        return docs

    r = LangChainEvidence(documents)
    r.select("rank", lambda ds: ds[::-1])
    r.select("compress", compress)
    return r.trace(query="What is required?", answer="Membership is required.")


def run():
    before, after = capture(False), capture(True)

    def check():
        result = compare_integrity(
            audit_evidence_integrity(before), audit_evidence_integrity(after), require_integrity=True
        )
        if len(result["new_issues"]) != 1 or result["unknown"]:
            raise ValueError("Expected one assessed loss.")

    for _ in range(5):
        check()
    times = []
    for _ in range(100):
        start = time.perf_counter_ns()
        check()
        times.append((time.perf_counter_ns() - start) / 1e6)
    tracemalloc.start()
    check()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    launches = []
    for _ in range(3):
        start = time.perf_counter_ns()
        subprocess.run(
            [sys.executable, "-c", "from contexttrace.cli import main; main(['--version'])"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        launches.append((time.perf_counter_ns() - start) / 1e6)
    return {
        "platform": platform.system(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "pairs": 100,
        "p50_ms": round(statistics.median(times), 3),
        "p95_ms": round(sorted(times)[94], 3),
        "peak_python_bytes": peak,
        "startup_median_ms": round(statistics.median(launches), 3),
        "trace_pair_bytes": sum(len(json.dumps(t.to_dict()).encode()) for t in (before, after)),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
