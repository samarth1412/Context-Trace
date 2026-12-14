import json
from pathlib import Path

import pytest

from benchmarks.real_world_rag import prompt_replay
from scripts.summarize_reviews import summarize


def test_unverified_app_source_never_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(prompt_replay.subprocess, "check_output", lambda _: b"invalid")
    with pytest.raises(ValueError, match="digest"):
        prompt_replay.formatter(tmp_path, "localRAG")


def test_result_card_covers_all_combinations():
    card = json.loads((prompt_replay.HERE / "prompt_results.json").read_text())
    combinations = {(r["app"], r["case"], r["cap"], r["stage"]) for r in card["rows"]}
    assert len(combinations) == len(card["rows"]) == card["comparisons"] == 120
    assert set(card["application_commits"]) == set(prompt_replay.APPS)
    assert all(r["observed"] == r["expected"] for r in card["rows"])
    lost = [r for r in card["rows"] if r["expected"] != "kept"]
    assert len(lost) == 48
    assert all(r["support_dropped"] and r["status"] == "block" for r in lost)


def submit(root: Path, name, **changes):
    root.mkdir(exist_ok=True)
    data = {
        "schema_version": "1.0",
        "demo": True,
        "run": 1,
        "status": "block",
        "review": "Block",
        "stage": "step-2",
        "seconds_to_open": 123456,
        "notes": "private text",
    }
    (root / name).write_text(json.dumps({**data, **changes}))


def test_trial_aggregation_is_anonymous_and_counts_distinct_runs(tmp_path):
    assert summarize(tmp_path)["complete_sets"] == 0
    root = tmp_path / "private-path"
    submit(root, "one.json")
    submit(root, "copy.json")
    submit(root, "three.json", run=3, stage="Unobserved interval", review="Pass")
    submit(root, "four.json", run=4, status="warn", review="Request review")
    submit(tmp_path / "partial", "one.json", review="Unsure")
    result = summarize(tmp_path)
    assert (
        result["complete_sets"]
        == result["partial_sets"]
        == result["duplicates_ignored"]
        == 1
    )
    assert all(
        text not in json.dumps(result) for text in ("private", "123456", "notes")
    )
    assert [r["disagreements"] for r in result["runs"]] == [0, 1, 0]
    assert result["runs"][0]["stages"] == {"compression": 2}
    submit(root, "conflict.json", review="Pass")
    with pytest.raises(ValueError, match="Conflicting"):
        summarize(tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        {"run": True},
        {"demo": False},
        {"run": 7},
        {"status": "pass"},
        {"review": "invalid"},
        {"stage": ["step-1"]},
        {"stage": "step-3"},
        {"seconds_to_open": -1},
        {"trace": "private"},
    ],
)
def test_reject_unknown_or_private_downloads(tmp_path, change):
    submit(tmp_path / "test", "response.json", **change)
    with pytest.raises(ValueError, match="Invalid"):
        summarize(tmp_path)
