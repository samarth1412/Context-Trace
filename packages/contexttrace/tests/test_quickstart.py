import json

from contexttrace.cli import main
from contexttrace.verify.ci import compare_for_ci


def test_offline_quickstart_and_replay(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["quickstart"]) == 0
    folder = tmp_path / ".contexttrace" / "quickstart"
    out = capsys.readouterr().out
    assert "BLOCK" in out and "PASS" in out and "3/4" in out and "4/4" in out
    assert (folder / "review.html").resolve().as_uri() in out
    assert main(["quickstart"]) == 0
    base = str(folder / "baseline.json")
    candidate = str(folder / "candidate.json")
    fixed = str(folder / "fixed.json")
    failure = compare_for_ci(base, candidate, show_ids=True)
    assert failure["status"] == "block" and failure["new_losses"] == 1
    assert failure["answer_support"] == {"before": 1, "after": 1}
    assert failure["findings"][0]["stage"] == "compression"
    assert compare_for_ci(base, fixed)["status"] == "pass"
    assert compare_for_ci(candidate, fixed)["resolved_losses"] == 1
    assert (
        json.loads((folder / "fixed.json").read_text())["metadata"]["revision"]
        == "fixed"
    )


def test_quickstart_preserves_existing_files(tmp_path):
    folder = tmp_path / "my check"
    folder.mkdir()
    existing = folder / "review.html"
    existing.write_text("existing notes")
    assert main(["quickstart", "--out", str(folder)]) != 0
    assert list(folder.iterdir()) == [existing]
    assert existing.read_text() == "existing notes"
