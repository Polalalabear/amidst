#!/usr/bin/env bash
# Run immediately after actions/checkout. PR checks keep the merge-ref checkout.
set -euo pipefail

checkout_sha="$(git rev-parse --verify HEAD)"
printf 'CHECKOUT_SHA=%s\n' "$checkout_sha" >> "$GITHUB_ENV"

{
  printf '## CI checkout `%s`\n\n' "$checkout_sha"
  printf '| Field | Value |\n| --- | --- |\n'
  printf '| `CHECKOUT_SHA` (`git rev-parse HEAD`) | `%s` |\n' "$checkout_sha"
  printf '| `EVENT_SHA` (`github.sha`) | `%s` |\n' "$GITHUB_SHA"
  printf '| Event / ref | `%s` / `%s` |\n' "$GITHUB_EVENT_NAME" "$GITHUB_REF"
  if [ "$GITHUB_EVENT_NAME" = pull_request ]; then
    printf '| `PR_HEAD_SHA` | `%s` |\n' "$PR_HEAD_SHA"
    printf '| `PR_BASE_SHA` | `%s` |\n' "$PR_BASE_SHA"
  fi
  printf '\n'
} | tee -a "$GITHUB_STEP_SUMMARY"
