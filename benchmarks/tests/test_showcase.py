import json
from zipfile import ZipFile

from scripts.build_trial_kit import ROOT, build


def test_archives_use_only_the_reviewed_demo_files(tmp_path):
    for showcase in (True, False):
        prefix = "demo/" if showcase else ""
        allowed = {prefix + "index.html", prefix + "START-HERE.html"}
        if showcase:
            allowed.update(
                {
                    "index.html",
                    "assets/demos/atlas-walkthrough.mp4",
                    "assets/demos/atlas-walkthrough.vtt",
                }
            )
        path = tmp_path / "archive.zip"
        build(path, showcase=showcase)
        original = path.read_bytes()
        build(path, showcase=showcase)
        assert path.read_bytes() == original
        with ZipFile(path) as archive:
            assert set(archive.namelist()) == allowed
            assert archive.testzip() is None
            for name in allowed:
                assert str(ROOT).encode() not in archive.read(name)
            assert archive.read(prefix + "index.html").decode() == (
                ROOT / "docs/demo/index.html"
            ).read_text(encoding="utf-8")


def test_showcase_matches_recorded_runs():
    demo = ROOT / "packages/contexttrace/contexttrace/dashboard/demo.json"
    first, *_, repaired = json.loads(demo.read_text(encoding="utf-8"))
    for run, count, status in [(first, 3, "block"), (repaired, 4, "pass")]:
        report = run["report"]
        assert report["requirements"]["retained"] == count
        assert report["requirements"]["expected"] == 4
        assert report["answer_support"]["after"] == 1
        assert report["status"] == status
        assert run["items"][1]["text"] == "The item must be unused."
        assert run["candidate"]["columns"][1]["order"] == ["window", "eligibility"]
    assert first["issues"][0]["transformation"] == "compression"
