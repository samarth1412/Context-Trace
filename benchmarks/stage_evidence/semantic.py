"""Replay the frozen pilot and additional meaning changes with the verified local NLI model."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from run import HERE, MANIFEST, langchain, plain

from contexttrace.verify.ci import compare_for_ci
from contexttrace.verify.preservation import local_classifier

CONTROLS = [
    ("The item must be used.", "Used items qualify.", "The item may be unused."),
    ("A photo ID is optional.", "A photo ID is not required.", "A badge is required."),
    (
        "Orders must arrive after noon.",
        "Orders must arrive before midnight.",
        "Orders must arrive before 9 am.",
    ),
]


def evaluate(model_path):
    data = (HERE / "manifest.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != MANIFEST:
        raise ValueError("Unexpected pilot inputs.")
    manifest = json.loads(data)
    classify = local_classifier(model_path)
    rows = []
    with TemporaryDirectory() as folder:
        base, candidate = (Path(folder) / name for name in ("base.json", "candidate.json"))

        def compare(case, build, variant, group, name):
            candidate.write_text(json.dumps(build(case, variant)))
            strict = compare_for_ci(base, candidate)
            review = compare_for_ci(base, candidate, classifier=classify, allow_paraphrases=True)
            rows.append(
                {
                    "source": case[0],
                    "pipeline": build.__name__,
                    "group": group,
                    "variant": name,
                    "strict": strict["status"],
                    "opt_in": review["status"],
                    **review["semantic_review"],
                }
            )

        for index, case in enumerate(manifest["sources"]):
            for build in (langchain, plain):
                base.write_text(json.dumps(build(case, "keep")))
                for variant, expected in manifest["variants"].items():
                    compare(case, build, variant, "loss" if expected else "benign", variant)
            for text in CONTROLS[index]:
                compare([*case[:-1], text], plain, "paraphrase", "control", text)

    summary = {}
    for name in ("loss", "benign", "control"):
        group = [r for r in rows if r["group"] == name]
        summary[name] = {
            "pairs": len(group),
            "strict_blocks": sum(r["strict"] == "block" for r in group),
            "opt_in_blocks": sum(r["opt_in"] == "block" for r in group),
            "opt_in_warnings": sum(r["opt_in"] == "warn" for r in group),
        }
    return {"manifest_sha256": MANIFEST, "summary": summary, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = evaluate(args.model)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))
