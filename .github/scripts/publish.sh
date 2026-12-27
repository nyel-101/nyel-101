#!/usr/bin/env bash
# Only stage this workflow's images. Skip an unchanged run.
set -euo pipefail
git add -- "$@"
if git diff --cached --quiet; then
  echo "Images are up to date."
  exit 0
fi
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git commit -m "Refresh profile graphics ($GITHUB_WORKFLOW)"
git pull --rebase origin "$GITHUB_REF_NAME"
git push origin "HEAD:$GITHUB_REF_NAME"
