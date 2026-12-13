# PostgreSQL CI integration and restore

## Requirement and scope

Verify the portfolio monorepo against ephemeral PostgreSQL 16 on pull requests, without accessing production, repository secrets, or deployment repositories. No application source, API contract, migration, or sync-manifest changes. CI-only tests live outside the synchronized backend directory.

## Plan and acceptance

- Start a PostgreSQL service with fixed disposable credentials, loopback-only application connection and two distinct database names.
- Assert the source schema is empty, apply the existing Alembic migrations, verify the revision and expected tables.
- Seed twice; expect 15 unique stocks, nine populated themes, eight calendar rows, unchanged theme/calendar contents, and two intentional refresh logs.
- Check DB-backed API endpoints and frontend response contracts using FastAPI TestClient with the actual PostgreSQL dependency; verify sample forecast shape, not model accuracy.
- Run PostgreSQL 16 pg_dump/pg_restore from the same service container to avoid client-version mismatch; restore into a separate empty database; fail on restore errors.
- Compare full rows (including JSON, timestamps and Alembic revision), column definitions, constraints, indexes and serial sequence state; rerun API checks using the restored DB in a new process.
- Leave existing frontend, backend, secret-filename and forecast tests intact. No backup archive is published; the temporary dump and service are discarded.

## Execution

Open the PR and inspect the Verify workflow, specifically PostgreSQL 16 integration and restore. A green result proves synthetic backup/restore compatibility, not existence or recoverability of historical production backups. PostgreSQL 16 is a chosen CI baseline, not a verified production version. API checks are in-process, not browser E2E. Seed calendar fixtures depend on current date; repeat runs must occur on the same day. No actual financial forecasting benchmark is part of this check.

## Task checklist

- [x] Implement scoped workflow and assertions.
- [ ] Confirm GitHub Actions completes successfully.
- [ ] Owner reviews PR; no automatic merge or deployment.
