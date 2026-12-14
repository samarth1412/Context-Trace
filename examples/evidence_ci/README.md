# Atlas returns policy

This offline app selects sentences from a fictional policy and extracts an answer. The selector can keep the entire answer and still drop an eligibility condition. Three reviewed spans protect the rule, the deadline and the condition.

## Reproduce a pull request

Use the ContextTrace 1.4.0 development wheel or source install. In a ContextTrace checkout, run `python -m pip install ./packages/contexttrace` from the repository root and change to `examples/evidence_ci`. In the standalone sample, start here with the same CLI on your path.

```bash
python -I pipeline.py --sentences 1 > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids
```

Expect exit 1. Answer support stays at 100%. Required evidence falls from 3/3 to 2/3. Run `contexttrace repair candidate.json` locally to inspect the missing clause.

```bash
python -I pipeline.py --sentences 2 > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids
```

Expect exit 0. The selector now keeps the condition. To see what happens without capture, run the next commands.

```bash
python -I pipeline.py --without-lineage > candidate.json
contexttrace compare baseline.json candidate.json --ci --show-ids
```

Expect exit 1 and 0/3 assessed. The check has insufficient evidence to say a clause disappeared.

## Run in GitHub Actions

Copy this directory, including `.github`, to the root of a separate repository. The [workflow](.github/workflows/evidence.yml) pins an exact ContextTrace development commit. That commit must be available in the referenced repository before a hosted run. If the release is squash-merged, update the pin to the published commit.

Start the base branch with the reviewed `baseline.json`. In a pull request, change `SENTENCE_LIMIT` to 1 in `pipeline.py`. Restore it to 2 in the next commit. The workflow runs the current app on each update, reads the baseline from the PR base commit and writes the comparison to the job summary. Public identifiers are enabled only because these labels are fictional.

Use the sample with synthetic data. Review workflow changes and changes to the capture code or baseline separately. The check depends on accurate capture. It cannot establish that the application reported every source, or that the final answer is true.
