"""Maintainer-run integration with the reviewed RAG From Scratch fusion function."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.documents import Document
from langchain_core.load import dumps, loads
from langchain_core.runnables import RunnableLambda

from contexttrace import LangChainEvidence, bind_langchain_qa, write_rag_trace
from contexttrace.verify.ci import compare_for_ci

REVISION = "1fdb7d0e4f1d3e731c8397332452715512f18667"
FUNCTION_SHA256 = "0bda8bd9e7f624a5336a051b8c0353dfb219a36c2b0941617ca277656a2a33f2"


def load_ranker(notebook):
    """Execute only the exact reviewed function. Skip cell imports and notebook setup."""
    for cell in json.loads(notebook.read_text(encoding="utf-8"))["cells"]:
        source = "".join(cell.get("source", []))
        if cell.get("cell_type") != "code" or "def reciprocal_rank_fusion(" not in source:
            continue
        for node in ast.parse(source).body:
            if isinstance(node, ast.FunctionDef) and node.name == "reciprocal_rank_fusion":
                function = ast.get_source_segment(source, node)
                if hashlib.sha256(function.encode()).hexdigest() != FUNCTION_SHA256:
                    raise ValueError("The ranker differs from the reviewed revision.")
                # Only locally constructed synthetic Document instances enter serialization.
                scope = {
                    "__builtins__": {"list": list, "enumerate": enumerate, "sorted": sorted},
                    "dumps": dumps,
                    "loads": lambda serialized: loads(serialized, allowed_objects=[Document]),
                }
                exec(compile(function, "<pinned-rank-fusion>", "exec"), scope)
                return scope["reciprocal_rank_fusion"]
    raise ValueError("No pinned ranking function found.")


def pipeline(fuse, limit):
    docs = []
    for unit, question, answer in [
        ("window", "What is the return window?", "Atlas accepts returns within 30 days."),
        ("eligibility", "Which items qualify?", "The item must be unused."),
    ]:
        doc = Document(id=unit, page_content=f"{question}\n{answer}")
        docs.append(bind_langchain_qa(doc, question=question, answer=answer))
    run = LangChainEvidence(docs)
    run.select("rank_fusion", RunnableLambda(lambda ds: [d for d, _ in fuse([ds, ds[:1]])]))
    selected = run.select("top_k", lambda ds: ds[:limit])
    return run.trace(query="What is the return window?", answer=selected[0].page_content.splitlines()[1])


def run(notebook):
    fuse = load_ranker(notebook)
    with TemporaryDirectory() as folder:
        base = write_rag_trace(pipeline(fuse, 2), Path(folder) / "base.json")
        results = {}
        for label, limit in (("shortened", 1), ("restored", 2)):
            current = write_rag_trace(pipeline(fuse, limit), Path(folder) / "candidate.json")
            report = compare_for_ci(base, current, show_ids=True, report_only=True)
            results[label] = report
        if (
            results["shortened"]["status"] != "warn"
            or results["shortened"]["new_losses"] != 2
            or {f["stage"] for f in results["shortened"]["findings"]} != {"top_k"}
            or results["restored"]["status"] != "pass"
        ):
            raise RuntimeError("Unexpected ranker integration outcome.")
        return {"revision": REVISION, "function_sha256": FUNCTION_SHA256, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.notebook), indent=2))
