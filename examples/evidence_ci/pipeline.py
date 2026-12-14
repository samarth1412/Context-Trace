"""A two-sentence policy, a configurable selector and an extractive answer."""

import argparse
import json

SENTENCE_LIMIT = 2
POLICY = "Atlas accepts returns within 30 days. This applies only when the item is unused."


def select_context(source, limit):
    return ". ".join(source.removesuffix(".").split(". ")[:limit]) + "."


def run(limit, capture=True):
    selected = select_context(POLICY, limit)
    answer = selected.split(". ", 1)[0].removesuffix(".") + "."
    context = {"id": "selected-1", "text": selected}
    if capture:
        context["metadata"] = {
            "contexttrace_evidence": {
                "schema_version": "1.0",
                "source_unit_id": "atlas_returns_policy",
                "transformation": "source_node_truncation",
                "source_text": POLICY,
                "material_spans": [
                    {"id": "return_rule", "role": "policy", "text": "Atlas accepts returns"},
                    {"id": "return_window", "role": "deadline", "text": "within 30 days"},
                    {"id": "unused_condition", "role": "condition", "text": "This applies only when the item is unused."},
                ],
            }
        }
    return {
        "query": "What is the Atlas return window?",
        "answer": answer,
        "contexts": [context],
        "citations": [{"claim": answer, "source_id": context["id"]}],
        "metadata": {"case_id": "atlas_returns"},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sentences", type=int, default=SENTENCE_LIMIT, choices=(1, 2))
    parser.add_argument("--without-lineage", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.sentences, capture=not args.without_lineage), indent=2))
