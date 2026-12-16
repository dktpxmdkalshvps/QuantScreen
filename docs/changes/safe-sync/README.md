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
