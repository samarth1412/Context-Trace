"""Run in an isolated interpreter so Python cannot reuse current SDK imports."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def evaluate(reference, pairs):
    sys.path.insert(0, reference)
    import contexttrace
    from contexttrace.verify.compare import compare_trace_files
    from contexttrace.verify.schema import load_trace
    from contexttrace.verify.trace_inspect import inspect_trace

    if contexttrace.__version__ != "1.3.0":
        raise ValueError("Expected ContextTrace 1.3.0.")
    rows = []
    with TemporaryDirectory() as directory:
        base, candidate = (Path(directory) / f"{name}.json" for name in ("base", "candidate"))
        for before, after in pairs:
            base.write_text(json.dumps(before))
            candidate.write_text(json.dumps(after))
            rows.append(
                {
                    "inspect_1_3": bool(
                        inspect_trace(load_trace(after))["evidence_integrity"]["issues"]
                    ),
                    "claims_1_3": compare_trace_files(base, candidate)["summary"]["regression"],
                }
            )
    return rows


if __name__ == "__main__":
    print(json.dumps(evaluate(sys.argv[1], json.load(sys.stdin))))
