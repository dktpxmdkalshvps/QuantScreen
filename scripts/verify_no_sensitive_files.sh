#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

FAILED=0

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  LIST_CMD="git ls-files"
  GREP_CMD=(git grep -n -I -E)
else
  echo "[warn] not inside a git repository; using filesystem scan fallback"
  LIST_CMD="find . -type f"
  GREP_CMD=(grep -RInE)
fi

echo "[check] scanning tracked/filesystem files for risky names..."
if eval "$LIST_CMD" | grep -E '(^|/)(\.env|\.env\..+|local\.db|quantscreen\.db|.*\.(sqlite|sqlite3|db))$' | grep -v -E '(^|/)\.env\.example$'; then
  echo "[fail] sensitive/runtime file detected"
  FAILED=1
fi

echo "[check] scanning for common secret tokens..."

SECRET_PATTERN='(postgresql://[^ ]+:[^ ]+@|DATABASE_URL=.*@|SECRET_KEY=.+|API_KEY=.+|PASSWORD=.+)'
# Connection strings that point at a loopback host are CI/local fixtures, not secrets.
LOCAL_ONLY='://[^[:space:]]*@(127\.0\.0\.1|localhost)([:/])'

# Remove only the loopback connection string itself, keeping the rest of the line inspectable,
# so a real secret sharing a line with a local DB URL is still reported.
report_secret_lines() {
  local found=0 line stripped
  while IFS= read -r line; do
    stripped=$(printf '%s\n' "$line" | sed -E "s#$LOCAL_ONLY##g")
    if printf '%s\n' "$stripped" | grep -q -E "$SECRET_PATTERN"; then
      printf '%s\n' "$line"
      found=1
    fi
  done
  return "$((found == 0))"
}

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if report_secret_lines < <(git grep -n -I -E "$SECRET_PATTERN" -- . \
    ':(exclude,glob)**/.env.example' \
    ':(exclude,glob)**/README.md' \
    ':(exclude)scripts/verify_no_sensitive_files.sh' || true); then
    echo "[fail] possible secret detected"
    FAILED=1
  fi
else
  if report_secret_lines < <(grep -RInE "$SECRET_PATTERN" . \
    --exclude='*.zip' \
    --exclude='.env.example' \
    --exclude='README.md' \
    --exclude='verify_no_sensitive_files.sh' \
    --exclude-dir='.git' \
    --exclude-dir='docs' \
    --exclude-dir='node_modules' \
    --exclude-dir='__pycache__' \
    --exclude-dir='.venv' \
    || true); then
    echo "[fail] possible secret detected"
    FAILED=1
  fi
fi

if [ "$FAILED" -eq 0 ]; then
  echo "[ok] no obvious sensitive files or tokens found"
else
  exit 1
fi
