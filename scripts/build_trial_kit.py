"""Package only the bundled synthetic runs and volunteer instructions."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from contexttrace.dashboard import render_dashboard

ROOT = Path(__file__).resolve().parents[1]


def build(destination: Path) -> None:
    demo = ROOT / "docs/demo"
    synthetic = ROOT / "packages/contexttrace/contexttrace/dashboard/demo.json"
    page = render_dashboard(json.loads(synthetic.read_text(encoding="utf-8")), demo=True)
    if page != (demo / "index.html").read_text(encoding="utf-8"):
        raise ValueError("Refresh the synthetic dashboard with scripts/build_evidence_demo.py.")
    entries = {
        "START-HERE.html": (demo / "START-HERE.html").read_text(encoding="utf-8"),
        "index.html": page,
    }
    destination.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination, "w") as archive:
        for name, content in entries.items():
            archive.writestr(ZipInfo(name), content.encode("utf-8"), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    path = ROOT / "out/ContextTrace-review-kit.zip"
    build(path)
    print(path)
