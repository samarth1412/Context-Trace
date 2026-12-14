## ContextTrace · BLOCK · Evidence regression detected

Case `atlas_returns`

| Check | Baseline | Candidate |
| --- | ---: | ---: |
| Answer support | 100% | 100% |
| Required evidence retained | 100% (3/3) | 67% (2/3) |
| Requirements assessed | 3/3 | 3/3 |

**1 new** · 1 current · 0 resolved

| Change | Captured stage | Source | Required item | Finding |
| --- | --- | --- | --- | --- |
| New · High | `source_node_truncation` | `atlas_returns_policy` | `unused_condition` (condition) | `material_span_dropped` |

- Verification regression detected.
- Keep the complete condition with the policy when shortening this source.

Regenerate the candidate from the application and rerun this check against the same baseline.
