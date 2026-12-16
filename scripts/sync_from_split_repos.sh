#!/usr/bin/env bash
set -euo pipefail
# Default is a read-only plan; no rsync --delete is used.
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$ROOT_DIR/scripts/sync_snapshot.py" "$@"
