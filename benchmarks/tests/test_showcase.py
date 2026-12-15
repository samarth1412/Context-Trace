import json
from struct import unpack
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
                    "pro/index.html",
                    "pro/app.js",
                    "pro/style.css",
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
        stages = run["candidate"]["columns"]
        assert stages[1]["order"] == ["window", "eligibility"]
        # The homepage follows the two rules. The detailed view also tracks the questions.
        rules = [i for i, item in enumerate(run["items"]) if item["role"] == "answer"]
        assert [run["items"][i]["text"] for i in rules] == [
            "The item must be unused.",
            "Atlas accepts returns within 30 days.",
        ]
        assert all(
            stage["states"][i] == "present" for stage in stages[:2] for i in rules
        )
        final = stages[-1]["states"]
        assert final[rules[1]] == "present"
        assert final[rules[0]] == ("missing" if status == "block" else "present")
    assert first["issues"][0]["transformation"] == "compression"


def test_homepage_has_a_shareable_preview():
    page = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    image = "assets/contexttrace-preview.png"
    public = "https://samarth1412.github.io/Context-Trace/"
    assert f'property="og:image" content="{public}{image}"' in page
    assert 'name="twitter:card" content="summary_large_image"' in page
    png = (ROOT / "docs" / image).read_bytes()
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert unpack(">II", png[16:24]) == (1200, 630)


def test_public_site_is_a_free_tool_and_sample_workspace():
    home = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    preview = (ROOT / "docs/pro/index.html").read_text(encoding="utf-8")
    assert 'id="pricing"' in home
    assert "$0 <span>MIT license" in home
    assert "$9 <span>USD / workspace / month" in home
    assert 'href="pro/index.html"' in home
    assert 'data-mode="preview"' in preview
    assert "connect-src 'none'" in preview
    assert all(item not in preview for item in ("<form", "<input", "/checkout"))
    assert (
        "Subscriptions aren’t open yet." in home
        and "Subscriptions aren’t open yet." in preview
    )
