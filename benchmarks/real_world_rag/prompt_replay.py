"""Replay frozen retrieval outputs through two pinned application formatters, offline."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import warnings
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from contexttrace import (
    LangChainEvidence,
    __version__,
    bind_langchain_evidence_lineage,
    write_rag_trace,
)
from contexttrace.verify.ci import compare_for_ci

HERE = Path(__file__).resolve().parent
# Hash the complete reviewed git blob before extracting a function. Never import an app.
APPS = {
    "localRAG": (
        "b48ea5629eb807f33126ae56410b3c2745becb1f",
        "src/rag_chat.py",
        "context_formatting",
        "6ee2355aabf13705a2c0fda3d2032132bd86719a5ee51666ba01ed10f3e92c73",
    ),
    "ollama-hf-rag-engine": (
        "65217fff190da07ee19903835f19a129c05f6c6a",
        "main.py",
        "format_docs",
        "7a32a66b3493f4544b173a017f824b44bdb1be90ca0b8b280d62f0f347dbc6af",
    ),
}
# One explicitly reviewed requirement per captured input. No stress or medical traces.
REQUIREMENTS = {
    "local_rag_chat_1": "nomic-embed-text` for local offline vector embeddings",
    "local_rag_chat_2": "The limit for the number of returned results",
    "ollama_hf_rag_engine_1": "Perform similarity-based search using FAISS",
    "ollama_hf_rag_engine_2": "If you don't know the answer, just say that you don't know.",
    "rag_chatbot_1": "retrieves the most relevant sections from the Embedding database",
    "rag_chatbot_2": 'TREE_SUMMARIZATION = "tree-summarization"',
}
CAPS = (384, 768, 1536)


def formatter(root: Path, app: str):
    revision, path, name, digest = APPS[app]
    blob = subprocess.check_output(
        [
            "git",
            "-C",
            str(root / app),
            "cat-file",
            "blob",
            f"{revision}:{path}",
        ]
    )
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError("Unexpected application source digest.")
    # Both reviewed formatters have no decorators, imports, annotations or external state.
    with warnings.catch_warnings():
        # A Windows path in an unrelated upstream docstring uses an invalid escape.
        warnings.filterwarnings("ignore", ".*invalid escape sequence.*", SyntaxWarning)
        module = ast.parse(blob)
    (node,) = (
        n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == name
    )
    namespace = {"__builtins__": {"enumerate": enumerate, "str": str}}
    exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), namespace)
    return namespace[name]


def capture(trace, prompt, span, stage, cap):
    from langchain_core.documents import Document

    source = Document(page_content=prompt, metadata={"chunk_id": "prompt"})
    bound = bind_langchain_evidence_lineage(
        source,
        source_document=source,
        material_spans=[{"id": "constraint", "role": "requirement", "text": span}],
    )
    run = LangChainEvidence([bound])

    def limit(docs):
        docs[0].page_content = docs[0].page_content[:cap]
        return docs

    def identity(docs):
        return docs

    run.select(
        "budget",
        limit if stage in ("budget", "gap") else identity,
        capture=stage != "gap",
    )
    run.select("assembly", limit if stage == "assembly" else identity)
    return run.trace(query=trace["query"], answer=trace["answer"])


def assess(report, expected):
    losses = [item for item in report["findings"] if item["change"] == "new"]
    observed = "kept"
    if len(losses) == 1:
        item = losses[0]
        observed = item["stage"]
        if (observed, item.get("after_stage"), item.get("through_stage")) == (
            "—",
            "source",
            "assembly",
        ):
            observed = "gap"
    elif losses:
        observed = "multiple"
    return {
        "expected": expected,
        "observed": observed,
        "status": report["status"],
        "unknown": report["unknown"],
        "claim_regression": report["claim_regression"],
        "support_dropped": report["answer_support"]["after"]
        < report["answer_support"]["before"],
    }


def replay(root: Path):
    from langchain_core.documents import Document

    rows = []
    with TemporaryDirectory() as directory:
        for app in APPS:
            format_docs = formatter(root, app)
            for case, span in REQUIREMENTS.items():
                trace = json.loads(
                    (HERE / "traces" / f"{case}.json").read_text(encoding="utf-8")
                )
                prompt = format_docs(
                    [Document(page_content=c["text"]) for c in trace["contexts"]]
                )
                if prompt.count(span) != 1:
                    raise ValueError(f"Check reviewed span in {app}/{case}")
                baseline = capture(trace, prompt, span, "unchanged", None)
                base = write_rag_trace(baseline, Path(directory) / "baseline.json")
                conditions = [("unchanged", None)] + [
                    (stage, cap)
                    for cap in CAPS
                    for stage in ("budget", "assembly", "gap")
                ]
                for stage, cap in conditions:
                    # The oracle reads the exact prefix directly, without using the recorder.
                    expected = "kept" if span in prompt[:cap] else stage
                    candidate = capture(trace, prompt, span, stage, cap)
                    path = write_rag_trace(
                        candidate, Path(directory) / "candidate.json"
                    )
                    result = compare_for_ci(base, path, show_ids=True)
                    rows.append(
                        dict(
                            app=app,
                            case=case,
                            stage=stage,
                            cap=cap,
                            **assess(result, expected),
                        )
                    )
    lost = [r for r in rows if r["expected"] != "kept"]
    retained = [r for r in rows if r["expected"] == "kept"]
    return {
        "sdk": __version__,
        "application_commits": {k: v[0] for k, v in APPS.items()},
        "inputs": len(REQUIREMENTS),
        "comparisons": len(rows),
        "expected": dict(Counter(r["expected"] for r in rows)),
        "attribution_errors": sum(r["expected"] != r["observed"] for r in rows),
        "losses_without_support_drop": sum(not r["support_dropped"] for r in lost),
        "losses_without_claim_regression": sum(not r["claim_regression"] for r in lost),
        "unblocked_losses": sum(r["status"] != "block" for r in lost),
        "retained_blocks": dict(
            Counter(
                "both"
                if r["unknown"] and r["claim_regression"]
                else "gap"
                if r["unknown"]
                else "claim"
                if r["claim_regression"]
                else "other"
                for r in retained
                if r["status"] == "block"
            )
        ),
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repos", type=Path, default=Path(".contexttrace/real_world_repos")
    )
    parser.add_argument(
        "--out", type=Path, help="Write per-comparison results without source text."
    )
    args = parser.parse_args()
    card = replay(args.repos)
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in card.items() if k != "rows"}, indent=2))
    if card["attribution_errors"] or card["unblocked_losses"]:
        raise SystemExit(1)
