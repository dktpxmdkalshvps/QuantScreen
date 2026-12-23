# Runtime scanner synchronization

## Scope
Mirror the merged NASDAQ scanner runtime snapshots into the review repository. Preserve integration-only migrations and existing intentional differences. No production database changes.

## Plan
Copy the pinned QS_render and QS_front source files and record their commit IDs in SYNC_MANIFEST.md. Keep the subsequent private S&P 500 work on its runtime review branches until merged.

## Verification
- [x] Pin runtime source commits and compare changed file list.
- [x] Verify the binary snapshot Git blob SHA.
- [ ] Confirm sync drift and CI on this PR.
- [ ] After runtime S&P 500 PRs merge, synchronize their merged commits in a separate PR.
