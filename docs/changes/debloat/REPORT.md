# Verification and size report

Base for this follow-up: PR #13 head a2d49ea667437ce6b6fb23830d730705933e0de2.

## What changed

- Add the previously missing read-only Sync drift workflow for PRs, main pushes, daily 06:00 KST and manual runs. It checks out all three public repositories but executes only the monorepo checker. No write token or deploy operation.
- Add drift tests and synthetic secret-scanner regressions to Safe snapshot sync.
- Use one Git snapshot reader in the sync planner and drift checker; retain source identity, symlink, deletion, clean-tree and plan-hash safeguards.
- Replace three repeated resource-sampling implementations with experiments/measurement.py. Existing runner entry points, return shapes and numerical prediction functions remain intact. Sampling overhead and wall/CPU/RSS observations naturally vary by machine/run; these are not bit-exact performance measurements.
- Correct the old CI/CD notice that incorrectly instructed automatic startup migrations.

## Size: the 50% target is NOT achieved

Physical lines, extensions .py/.tsx/.ts/.css/.mjs/.js/.sh, tracked project files only; dependencies, generated output, docs, YAML, data, JSON results and demo media are excluded. Empty/comment lines are included. Tests are reported separately rather than deleted.

| Metric | Before follow-up | After follow-up |
|---|---:|---:|
| Implementation source lines (excluding tests/ and test_*.py) | 6,586 | 6,549 |
| All source lines including tests | 7,923 | 7,948 |

The production-facing frontend/backend source is untouched. Research numerical functions were compared as Python ASTs against the pre-change source: Phase 1 forecast/load_series; Phase 2 predict/arima_css/build_features/training_examples/summarize; Phase 3 predict/targets/features/training_examples/evaluate/pooled_comparison are identical. Existing predictions, seeds, training boundaries, stored research evidence and migration history were not deleted or retargeted.

The implementation reduction is 37 lines (0.56%) for this follow-up. New regression tests add net source lines. Do not count these tests as bloat, claim that media compression is code reduction, or claim the 50% request was completed. PR #13's earlier removal of duplicate backend trees is separate and must not be attributed to this follow-up.

## Local verification

Python 3.12 isolated venv, pip check clean. Separate processes avoid historical modules named benchmark.py colliding:

- Safe synchronization 9, drift 8, secret scanner 3, shared measurement 2.
- Public API 10, read-only runtime 4, startup/schema 4.
- Pipeline 19; Phase 2 8; Phase 4 ledger validation 4; daily/research validation 14; risk Phase 3 8.
- Total: 93 tests, all passed.
- Frontend TypeScript and Next.js production build passed; application source is unchanged.
- All four workflow YAML files parsed.

CI must verify the exact pushed head, including PostgreSQL 16/18 ingestion and disposable backup/restore and the actual three-repository drift comparison. These results do not establish an operational backup, real-provider acquisition, model superiority or production compatibility. Production database changes, split-repository changes, merge and deployment are outside this follow-up.
