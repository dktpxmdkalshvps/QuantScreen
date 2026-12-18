# Cleanup and drift automation

Baseline: PR #13 head a2d49ea667437ce6b6fb23830d730705933e0de2.

Requirements: preserve externally visible behavior, API shapes, migration history, existing tests, research targets/seeds/sampling, stored results and reproducibility; fix missing drift automation; remove redundant implementation rather than minifying code or deleting evidence.

Scope: QuantScreen review repository only. QS_front, QS_render, production DB, environment variables and deployment resources are unchanged. Runtime application files remain byte-for-byte unchanged to preserve split repository synchronization.

Tasks:
- Add PR/main/daily/manual read-only drift workflow with sibling public repository checkouts.
- Run drift unit tests and secret-scanner regression tests in CI.
- Share repeated research resource measurement while preserving wrappers/output contracts.
- Consolidate drift/sync Git snapshot traversal without weakening safety checks.
- Run existing suites, numerical parity tests, frontend build/typecheck and PostgreSQL 16/18 CI.
- Publish honest source-line measurements; no tests, reports, data or demo media may be deleted to manufacture 50%.

The requested 50% is a target, not evidence that half the existing implementation is dead. Stop removal when it would sacrifice functionality or provenance. Record the achieved reduction and remaining constraints.
