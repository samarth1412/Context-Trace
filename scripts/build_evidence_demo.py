"""Regenerate the public dashboard using only the bundled synthetic FAQ app."""

import argparse
import json
import runpy
from pathlib import Path

from contexttrace.dashboard import comparison, render_dashboard
from contexttrace.verify.preservation import local_classifier

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "packages/contexttrace/contexttrace/dashboard/demo.json"
PAGE = ROOT / "docs/demo/index.html"
CASES = [
    ("truncate", "Context truncation"),
    ("drop", "Dropped document"),
    ("gap", "Capture gap"),
    ("paraphrase", "Reworded answer"),
    ("reversal", "Reversed meaning"),
    ("split", "Split fragments"),
    ("fixed", "Restored answer"),
]


def build(model):
    classify = local_classifier(model)
    pipeline = runpy.run_path(str(ROOT / "examples/langchain_stages/run.py"))["pipeline"]
    base = pipeline()
    return [
        comparison(base, pipeline(scenario), title=title, classifier=classify, allow_paraphrases=True)
        for scenario, title in CASES
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Recompute the synthetic data with the verified NLI artifact.")
    args = parser.parse_args()
    if args.model:
        ASSET.write_text(json.dumps(build(args.model), separators=(",", ":")) + "\n", encoding="utf-8")
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(
        render_dashboard(json.loads(ASSET.read_text(encoding="utf-8")), demo=True), encoding="utf-8"
    )
