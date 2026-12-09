#!/usr/bin/env bash
# Verifies that no file outside frontend/ was created, modified or deleted since the baseline.
set -euo pipefail
cd "$(dirname "$0")/../.."
BASE=frontend/.baseline/checksums-before.txt
NOW=$(mktemp)
find . -path ./frontend -prune -o -type f -print0 | xargs -0 shasum -a 256 | sort -k2 > "$NOW"
if diff -q "$BASE" "$NOW" >/dev/null; then
  echo "INTEGRITY OK: $(wc -l < "$NOW" | tr -d ' ') files outside frontend/ identical to baseline ($(cat frontend/.baseline/recorded_at.txt))"
  rm -f "$NOW"; exit 0
else
  echo "INTEGRITY DIFFERENCES:"; diff "$BASE" "$NOW" || true; rm -f "$NOW"; exit 1
fi
