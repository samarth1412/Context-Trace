"""Count voluntary trial responses by folder. Never export notes, paths or timings."""

import argparse
import json
from collections import Counter
from pathlib import Path

DEMO = (
    Path(__file__).resolve().parents[1]
    / "packages/contexttrace/contexttrace/dashboard/demo.json"
)
ASSIGNED = (1, 3, 4)
KEYS = {
    "schema_version",
    "demo",
    "run",
    "status",
    "review",
    "stage",
    "notes",
    "seconds_to_open",
}
DECISIONS = {"block": "Block", "pass": "Pass", "warn": "Request review"}


def response(path, runs):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ValueError
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != KEYS:
        raise ValueError
    index = data["run"]
    if type(index) is not int or index not in ASSIGNED:
        raise ValueError
    run = runs[index - 1]
    options = {
        f"step-{i}": c["name"] for i, c in enumerate(run["candidate"]["columns"])
    }
    options.update({s: s for s in ("Unsure", "None", "Unobserved interval")})
    if (
        data["demo"] is not True
        or data["schema_version"] != "1.0"
        or data["status"] != run["report"]["status"]
        or data["review"] not in [*DECISIONS.values(), "Unsure"]
        or not isinstance(data["stage"], str)
        or data["stage"] not in options
        or not isinstance(data["notes"], str)
        or len(data["notes"]) > 1000
        or type(data["seconds_to_open"]) is not int
        or data["seconds_to_open"] < 0
    ):
        raise ValueError
    return index, (data["review"], options[data["stage"]])


def summarize(root):
    runs = json.loads(DEMO.read_text(encoding="utf-8"))
    results = {i: [] for i in ASSIGNED}
    complete = partial = duplicates = 0
    for folder in sorted(root.iterdir()):
        if folder.name.startswith("."):
            continue
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("Put each response set in its own subdirectory.")
        collected = {}
        for path in sorted(folder.glob("*.json")):
            try:
                index, entry = response(path, runs)
            except (OSError, ValueError, RecursionError):
                raise ValueError(
                    "Invalid or unassigned review. Check the three trial downloads."
                ) from None
            if index in collected:
                if collected[index] != entry:
                    raise ValueError(
                        "Conflicting decisions for one run in the same folder."
                    )
                duplicates += 1
            collected[index] = entry
        if not collected:
            continue
        if len(collected) == len(ASSIGNED):
            complete += 1
        else:
            partial += 1
        for index, entry in collected.items():
            results[index].append(entry)

    summary = []
    for index, entries in results.items():
        run = runs[index - 1]
        displayed = DECISIONS[run["report"]["status"]]
        summary.append(
            {
                "run": index,
                "title": run["title"],
                "displayed": displayed,
                "responses": len(entries),
                "decisions": dict(Counter(choice for choice, _ in entries)),
                "stages": dict(Counter(stage for _, stage in entries)),
                "disagreements": sum(
                    choice not in (displayed, "Unsure") for choice, _ in entries
                ),
            }
        )
    return {
        "complete_sets": complete,
        "partial_sets": partial,
        "duplicates_ignored": duplicates,
        "runs": summary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", type=Path, help="One anonymous folder per response set."
    )
    args = parser.parse_args()
    try:
        print(json.dumps(summarize(args.root), indent=2))
    except ValueError as exc:
        parser.error(str(exc))
    except OSError:
        parser.error("Cannot read the response directory.")
