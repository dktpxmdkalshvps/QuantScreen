# Snapshot synchronization safety

`bash scripts/sync_from_split_repos.sh` is now a read-only dry-run. It no longer
executes rsync or automatic deletion. It reads committed source trees, verifies
repository identities, and prints create/update/deletion-candidate hashes.
Working-tree modifications in sources are not silently copied.

Explicit apply requires a fresh `--plan-hash`, a dedicated non-main branch and
clean sources/target (including untracked files). Any deletion candidate blocks
ALL writes, so unique research or migration files cannot be removed by a copy.
Unexpected origins, symlinks and changed reviewed plans are rejected. The manifest
is written only on accepted apply and records exact source commits.

```bash
bash scripts/sync_from_split_repos.sh
bash scripts/sync_from_split_repos.sh --dry-run
# Only after reviewing the exact printed plan, with no deletion candidates:
bash scripts/sync_from_split_repos.sh --apply --plan-hash HASH_FROM_REVIEWED_PLAN
```

QS_FRONT_PATH/QS_RENDER_PATH may select clean clones of the expected repositories.
Relative overrides resolve against this repository root. Apply is a reversible
working-tree copy, not a commit, push or deployment. Multiple file replacements
are not a transaction: interruption can leave a partially updated working tree;
review git diff and recover on the feature branch. No deletion override exists.
Six isolated git-fixture tests cover default CLI behavior, successful explicit
apply, stale hashes, dirty sources, cross-project paths, symlinks, and preservation
of unique migration files. No application snapshots were applied in this task.

## Direction, ownership and legitimate deletion

This bridge does not resolve two competing source repositories. During the
transition QS_render owns deployed backend releases and QS_front owns deployed
frontend releases; QuantScreen owns research/pipeline code. Never edit the same
application behavior independently in both. Link deployment PRs to their mirrored
monorepo PR and record source/release SHAs. A plan hash binds content, not intent;
a reviewer still checks direction, scope, migrations and research preservation.

A legitimate deletion uses an ordinary, explicit PR, not a script override:
create a dedicated branch; list each exact tracked path and why it is obsolete;
inspect dependants and research/migration ownership; run `git rm -- EXACT_PATH`
for each reviewed path; inspect the diff; run relevant checks; obtain review and
merge. Historical migrations require a separate migration-retention decision.
Regenerate the dry-run after the deletion PR lands. Do not run rm/rsync to force
a blocked apply through. If monorepo-only files are intended to stay, a deletion
candidate means this bridge is unsuitable; reconcile through an ordinary scoped
copy PR instead of treating it as deletion approval.

Target architecture (proposal, NOT implemented): make QuantScreen canonical,
point deployments at frontend/backend root directories, verify secrets/build and
startup parity in previews, then disable split-repo auto deployment and archive
bridge use. Switch production routing only after an explicit migration rollout.
Until that cutover is verified, split repositories remain the deployment truth.
