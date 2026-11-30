#!/usr/bin/env bash
# CI review: run Claude Code headless against one file and save structured findings.
set -euo pipefail
cd "$(dirname "$0")"

TARGET="${1:-src/api/parcelTotals.ts}"
PRIOR_FILE="${PRIOR_FINDINGS:-prior-findings.json}"
PRIOR="$(cat "$PRIOR_FILE" 2>/dev/null || echo '[]')"

PROMPT="Review $TARGET for bugs and security problems only (no style comments).
Report each issue with file, line, severity (critical/high/medium/low), issue and suggestion.
These findings were already reported on a previous run. Do NOT report them again, only new or still-unreported issues:
$PRIOR"

claude -p "$PROMPT" \
  --output-format json \
  --json-schema "$(cat review-schema.json)" \
  --allowedTools "Read,Grep,Glob" \
  --max-turns 8 \
  < /dev/null > answers/cc5.json
