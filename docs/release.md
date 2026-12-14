# Release Runbook

ContextTrace releases the Python SDK from `packages/contexttrace` and publishes
wheel and source distributions to PyPI.

## Prepare

1. Update the version in `packages/contexttrace/pyproject.toml` and
   `packages/contexttrace/contexttrace/_version.py`.
2. Update the package version assertion, changelog, and `release/vX.Y.Z.md`.
3. Confirm generated state remains ignored: `.contexttrace/`, `out/`, build
   directories, temporary environments, logs, and local secrets.
4. Run the full test suite and frontend checks.

## Build And Smoke Test

PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/release_check.ps1
```

macOS/Linux:

```bash
bash scripts/release_check.sh
```

The script builds wheel and sdist artifacts, runs `twine check`, installs the
wheel in a fresh environment, and exercises the CLI, imports, demo, report, and
doctor commands.

Inspect the distributions before publication:

```bash
python -m zipfile -l packages/contexttrace/dist/contexttrace-X.Y.Z-py3-none-any.whl
python -m tarfile -l packages/contexttrace/dist/contexttrace-X.Y.Z.tar.gz
```

No secret, database, report, cache, benchmark output, or local environment file
may appear in either archive.

## Publish

The `Release Python SDK` workflow uses trusted publishing through the
`pypi` environment. Select the tested revision and verify its full SHA.
Choose `publish_target=none` for a build without uploads. For publication,
select `publish_target=pypi` after checks pass. Use `testpypi` only for an
intentional test-index upload. Download `contexttrace-dist` from the
publishing run and compare its digests with the files listed by PyPI.

Tag the exact tested commit:

```bash
git tag vX.Y.Z
git push origin vX.Y.Z
```

Create a GitHub release from that tag using `release/vX.Y.Z.md` and attach the
built wheel, source distribution, and versioned benchmark evidence archive.

For staged evidence releases, use the checked-in public study files at the
tagged revision. This excludes private responses, models and local traces.

```bash
git archive --format=zip --prefix=contexttrace-benchmark-evidence-vX.Y.Z/ -o contexttrace-benchmark-evidence-vX.Y.Z.zip vX.Y.Z benchmarks/stage_evidence benchmarks/real_world_rag/prompt-results.md benchmarks/real_world_rag/prompt_results.json benchmarks/real_world_rag/prompt_replay.py
```

For the older calibration studies, build from the canonical local bundles.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/package_benchmark_evidence.ps1 -Version X.Y.Z
```

## Verify

Install from PyPI in a new virtual environment and run:

```bash
python -m pip install contexttrace==X.Y.Z
contexttrace --version
contexttrace quickstart
contexttrace init --ci
contexttrace init
contexttrace demo --dataset refund_policy
contexttrace report --last
contexttrace doctor
python -c "from contexttrace import ContextTrace, __version__; print(__version__, ContextTrace.__name__)"
```

The GitHub tag, GitHub release, PyPI version, package metadata, and CLI version
must all match before the release is complete.
