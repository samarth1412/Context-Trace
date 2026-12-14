"""Verify the project a developer gets from the base wheel."""

import re
import runpy
import sys
from pathlib import Path

import pytest

from contexttrace import __version__
from contexttrace.cli import main
from contexttrace.verify.ci import compare_for_ci

ROOT = Path(__file__).resolve().parents[3]
BASE = Path("evals/contexttrace/baseline.json")
SCRIPT = BASE.with_name("capture.py")
WORKFLOW = Path(".github/workflows/contexttrace.yml")


@pytest.fixture(autouse=True)
def consumer(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def test_ci_starter_is_standalone_and_reproducible(monkeypatch, capsys):
    assert main(["init", "--ci"]) == 0
    assert "report-only" in capsys.readouterr().out
    before = {p: p.read_bytes() for p in Path().rglob("*") if p.is_file()}
    assert set(before) == {BASE, SCRIPT, WORKFLOW}
    assert main(["init", "--ci"]) == 0
    assert before == {p: p.read_bytes() for p in before}

    for args, expected, kept in [(["--truncate"], "block", 3), ([], "pass", 4)]:
        monkeypatch.setattr(
            sys, "argv", [str(SCRIPT), "--out", "candidate.json", *args]
        )
        runpy.run_path(str(SCRIPT), run_name="__main__")
        report = compare_for_ci(BASE, "candidate.json", show_ids=True)
        assert report["status"] == expected
        assert report["requirements"]["retained"] == kept
        assert report["requirements"]["assessed"] == 4 and not report["unknown"]
        assert report["answer_support"] == {"before": 1, "after": 1}
        if args:
            assert report["findings"][0]["stage"] == "compression"
            assert (
                compare_for_ci(BASE, "candidate.json", report_only=True)["status"]
                == "warn"
            )

    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--out", str(BASE)])
    with pytest.raises(SystemExit, match="2"):
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert BASE.read_bytes() == before[BASE]


def test_ci_pin_matches_the_copyable_examples():
    assert main(["init", "--ci"]) == 0
    workflow = WORKFLOW.read_text()
    assert f'contexttrace=={__version__}"' in workflow
    assert 'report_only: "true"' in workflow
    assert "show_ids:" not in workflow and "pull_request_target:" not in workflow
    assert "persist-credentials: false" in workflow and "contents: read" in workflow
    assert (
        "fetch-depth: 0" in workflow
        and "github.event.pull_request.base.sha" in workflow
    )
    assert (
        "evals/contexttrace/baseline.json" in workflow
        and "RUNNER_TEMP/candidate.json" in workflow
    )
    ref = re.search(
        r"samarth1412/Context-Trace/\.github/actions/contexttrace-rag-eval@[a-f0-9]{40}",
        workflow,
    )
    assert ref
    for path in ("docs/ci.md", "examples/evidence_ci/.github/workflows/evidence.yml"):
        assert ref.group() in (ROOT / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("file", [BASE, SCRIPT, WORKFLOW])
def test_edited_files_are_never_overwritten(file):
    file.parent.mkdir(parents=True)
    file.write_text("existing")
    assert main(["init", "--ci"]) != 0
    assert main(["init", "--ci", "--force"]) == 2
    assert [p for p in Path().rglob("*") if p.is_file()] == [file]
    assert file.read_text() == "existing"


def test_refuse_symlinked_workflow_directory():
    target = Path("elsewhere")
    target.mkdir()
    Path(".github").symlink_to(target, target_is_directory=True)
    assert main(["init", "--ci"]) != 0
    assert not BASE.exists() and not list(target.iterdir())


def test_config_options_and_ci_setup_stay_separate():
    assert main(["init", "--ci", "--path", "custom.yaml"]) == 2
    assert not WORKFLOW.exists()
    assert main(["init", "--path", "custom.yaml"]) == 0
    original = Path("custom.yaml").read_bytes()
    assert main(["init", "--ci"]) == 0
    assert Path("custom.yaml").read_bytes() == original
