"""Build separate, allowlisted archives for reviewers and the offline product tour."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from contexttrace.dashboard import render_dashboard

ROOT = Path(__file__).resolve().parents[1]


def build(destination: Path, *, showcase: bool = False) -> None:
    demo = ROOT / "docs/demo"
    synthetic = ROOT / "packages/contexttrace/contexttrace/dashboard/demo.json"
    page = render_dashboard(
        json.loads(synthetic.read_text(encoding="utf-8")), demo=True
    )
    if page != (demo / "index.html").read_text(encoding="utf-8"):
        raise ValueError(
            "Refresh the synthetic dashboard with scripts/build_evidence_demo.py."
        )
    prefix = "demo/" if showcase else ""
    entries = {
        prefix + "START-HERE.html": (demo / "START-HERE.html").read_bytes(),
        prefix + "index.html": page.encode("utf-8"),
    }
    if showcase:
        for name in (
            "index.html",
            "pro/index.html",
            "pro/app.js",
            "pro/style.css",
            "assets/demos/atlas-walkthrough.mp4",
            "assets/demos/atlas-walkthrough.vtt",
        ):
            entries[name] = (ROOT / "docs" / name).read_bytes()
    destination.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(destination, "w") as archive:
        for name, content in entries.items():
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    path = ROOT / "out/ContextTrace-review-kit.zip"
    build(path)
    print(path)
    showcase = ROOT / "out/ContextTrace-showcase.zip"
    build(showcase, showcase=True)
    print(showcase)
