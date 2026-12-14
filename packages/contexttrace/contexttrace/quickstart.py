"""Run a small FAQ regression and repair with the base SDK."""

from __future__ import annotations

import json
import shlex
from importlib.resources import files
from pathlib import Path

from contexttrace._version import __version__
from contexttrace.dashboard import comparison, render_dashboard
from contexttrace.faq_example import pipeline as _pipeline


def _write_examples(folder: Path, outputs: dict[str, str]) -> None:
    """Check every destination before writing. Never replace an edited file."""
    pending = []
    for name, content in outputs.items():
        path = folder / name
        parent = folder
        for part in Path(name).parts[:-1]:
            parent = parent / part
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f"Expected a local directory at {parent}.")
        if path.is_symlink() or (
            path.exists()
            and (not path.is_file() or path.read_text(encoding="utf-8") != content)
        ):
            raise ValueError(
                f"Keeping existing {path}. Run in a fresh directory to compare files."
            )
        if not path.exists():
            pending.append((path, content))
    for path, content in pending:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)


def _example():
    traces = {name: _pipeline(name) for name in ("baseline", "candidate", "fixed")}
    runs = [
        comparison(traces["baseline"], traces[key], title=title)
        for key, title in (
            ("candidate", "Truncated answer"),
            ("fixed", "Restored answer"),
        )
    ]
    return traces, runs


def init_ci(folder: Path) -> str:
    """Generate a runnable starter without executing any project code."""
    traces, runs = _example()
    reports = [run["report"] for run in runs]
    if any(
        r["status"] != status
        or r["unknown"]
        or r["requirements"]["assessed"] != 4
        or r["requirements"]["retained"] != kept
        for r, status, kept in zip(reports, ("block", "pass"), (3, 4))
    ):
        raise ValueError(
            "The bundled regression or repair produced an unexpected result."
        )
    assets = files("contexttrace")
    workflow = assets.joinpath("github.yml").read_text(encoding="utf-8")
    outputs = {
        "evals/contexttrace/baseline.json": json.dumps(
            traces["baseline"].to_dict(), indent=2
        )
        + "\n",
        "evals/contexttrace/capture.py": assets.joinpath("faq_example.py").read_text(
            encoding="utf-8"
        ),
        ".github/workflows/contexttrace.yml": workflow.replace(
            "__VERSION__", __version__
        ),
    }
    _write_examples(folder, outputs)
    return "\n".join(
        [
            "ContextTrace CI · synthetic FAQ · local strict checks",
            "BLOCK  Truncated answer  3/4 kept   |   PASS  Repair  4/4 kept",
            "",
            "Review these three files before committing them:",
            *[f"  {name}" for name in outputs],
            "",
            "1. Run the example from your repository root:",
            "   python evals/contexttrace/capture.py --truncate --out .contexttrace/candidate.json",
            "   contexttrace compare evals/contexttrace/baseline.json .contexttrace/candidate.json --ci --report-only",
            "2. Remove --truncate and run both commands again. Expect PASS.",
            "3. Review the synthetic baseline and workflow. The first PR adds the baseline.",
            "   After merge, choose Run workflow. Future PRs compare against the base commit.",
            "",
            "CI starts in report-only mode. Replace the example with sanitized data and your selectors.",
            "Keep private traces out of Git. See https://github.com/samarth1412/Context-Trace/blob/main/docs/ci.md",
        ]
    )


def run_example(folder: Path) -> str:
    traces, runs = _example()
    outputs = {
        f"{name}.json": json.dumps(trace.to_dict(), indent=2) + "\n"
        for name, trace in traces.items()
    }
    outputs["review.html"] = render_dashboard(runs, demo=True)
    _write_examples(folder, outputs)
    lines = ["Atlas FAQ · synthetic data", ""]
    for run in runs:
        report = run["report"]
        req = report["requirements"]
        lines.append(
            f"{report['status'].upper():5}  {run['title']}  ·  "
            f"{report['answer_support']['after']:.0%} answer support  ·  "
            f"{req['retained']}/{req['expected']} required items kept"
        )
    lines.extend(
        [
            "",
            "Compression removed “The item must be unused.” The repair keeps both FAQ fields.",
            f"Open {(folder / 'review.html').resolve().as_uri()}",
            "",
            "Replay the checks in order. The first exits 1 and the second exits 0.",
            f"  cd {shlex.quote(str(folder))}",
            "  contexttrace compare baseline.json candidate.json --ci --show-ids",
            "  contexttrace compare baseline.json fixed.json --ci --show-ids",
        ]
    )
    return "\n".join(lines)
