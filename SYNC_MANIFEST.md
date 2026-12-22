# Sync Manifest

`QuantScreen` is the review repository. Application sources were copied from these
committed runtime snapshots on 2026-12-22 KST; no automatic deletions or production
changes were performed.

| Area | Source repository | Snapshot commit |
|---|---|---|
| Frontend | QS_front | 4f9fa0013f08a910f90edb96dc0a679d77ff5a4e |
| Backend | QS_render | d32feac458f2590160c0a62032166cc98ba0a165 |

The existing intentional differences remain in scripts/sync_drift_allow.txt,
including integration-only migrations and root-level test/workflow copies.
That list was not expanded. Sync drift continues to compare against runtime main;
subsequent runtime changes require another snapshot update.
