# Sync Manifest

`QuantScreen` is the review entry point. The deployment repositories are the source of
truth for application code: `frontend/` mirrors `QS_front` and `backend/` mirrors
`QS_render` as committed snapshots.

| Area | Source repository | Snapshot commit | Recorded |
|---|---|---|---|
| Frontend | `QS_front` | `90f77118be4fa700021a7c34dad608fd6d4e7bb5` (2026-12-15, #1) | 2026-12-17 KST |
| Backend | `QS_render` | `ca657480e040207cf401147af68af11e63a36406` (2026-12-17 13:27 KST, #4) | 2026-12-17 KST |

## Intentional differences

Every difference that is meant to stay is listed in
[`scripts/sync_drift_allow.txt`](scripts/sync_drift_allow.txt) with a reason, for example
the two integration-only migrations that the production database does not have yet.
Anything else is drift and fails the `Sync drift` workflow.

## How this is checked

- CI: `.github/workflows/sync-drift.yml` runs on changes under `backend/` or `frontend/`,
  on `main` push, and daily at 06:00 KST. A failure means this snapshot is stale.
- Locally, with clones beside this repository:

  ```bash
  QS_FRONT_PATH=../QS_front QS_RENDER_PATH=../QS_render python3 scripts/check_sync_drift.py
  ```

## How to update this snapshot after a deployment-repository merge

```bash
./scripts/sync_from_split_repos.sh                 # dry-run plan, writes nothing
./scripts/sync_from_split_repos.sh --apply --plan-hash <hash from the plan>
```

`--apply` needs a dedicated feature branch, clean sources and target, and refuses if the
plan changed. It never deletes and never commits, pushes, or deploys. It rewrites this
file as a short commit list; keep any extra notes in
[`docs/CODE_SYNC_POLICY.md`](docs/CODE_SYNC_POLICY.md) or in the allow file instead.
