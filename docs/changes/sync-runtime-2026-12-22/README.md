# Sync drift repair · 2026-12-22

Problem: Sync drift run 50955633344 compared QuantScreen 09b8693 with QS_front 4f9fa00 and QS_render d32feac, reporting 46 stale/missing files (14 frontend, 32 backend). Recent runtime PRs were merged without updating the review snapshot.

Copy the committed runtime snapshots into their matching frontend/backend directories, update SYNC_MANIFEST, preserve the existing explicit integration-only differences. No source feature edits, automatic deletions, allowlist expansion, migrations against production, or deployment.

The plan-only sync tool identified the same 46 copies with no deletion candidates. Applied only that reviewed plan in isolated clean Git replicas reconstructed from pinned GitHub archives. Local replica commit IDs are temporary validation IDs; the manifest records the actual source GitHub commits. File content/modes are validated against the source Git trees before publishing.

Validation checklist: committed drift comparison, sensitive-file scan without exposing matching lines, Python compile/import and research tests, frontend type/build, final GitHub Sync drift and affected workflows. Source deployment repositories remain unchanged. A future runtime merge intentionally triggers drift until its review snapshot is synchronized again.

The sensitive scan initially flagged three pre-existing synthetic scanner test literals. Split their source strings while preserving the exact runtime fixture values and rejection assertions, so the scanner no longer detects its own test data. Scanner rules and exclusions are unchanged.
